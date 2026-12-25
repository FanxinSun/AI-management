# Types text into (or reads) the console this process is attached to (WriteConsoleInput / ReadConsoleOutputCharacter).
# Launched by send_to_tty.sh through the TARGET session's WSL interop socket
# (WSL_INTEROP=/run/WSL/<relay>_interop), which makes this process a child of
# that tab's wsl.exe. It detaches from its own private console and attaches to
# its parent's console (the target Windows Terminal tab) before interacting.
# Text arrives base64(UTF-8) in $env:BRIDGE_B64; "\r" is sent as an Enter key.
# BRIDGE_SUBMIT=1 (Claude Code / Codex targets): afterwards send lone Enters and
# (for Claude targets when screen buffer is readable) verify submission.
# Pre-send guard: inspects CONOUT$ screen tail so an open TUI dialog/picker
# (AskUserQuestion, permission prompt, trust dialog) is never answered by Enter.
# Set BRIDGE_FORCE_SEND=1 to bypass screen checks; BRIDGE_READ_ONLY=1 to dump screen.
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Threading;

public static class ConIn {
  [StructLayout(LayoutKind.Explicit, CharSet=CharSet.Unicode)]
  public struct KEY_EVENT_RECORD {
    [FieldOffset(0)] public int bKeyDown;
    [FieldOffset(4)] public short wRepeatCount;
    [FieldOffset(6)] public short wVirtualKeyCode;
    [FieldOffset(8)] public short wVirtualScanCode;
    [FieldOffset(10)] public char UnicodeChar;
    [FieldOffset(12)] public int dwControlKeyState;
  }
  [StructLayout(LayoutKind.Explicit)]
  public struct INPUT_RECORD {
    [FieldOffset(0)] public short EventType;
    [FieldOffset(4)] public KEY_EVENT_RECORD KeyEvent;
  }
  [StructLayout(LayoutKind.Sequential)]
  public struct COORD { public short X; public short Y; }
  [StructLayout(LayoutKind.Sequential)]
  public struct SMALL_RECT { public short Left; public short Top; public short Right; public short Bottom; }
  [StructLayout(LayoutKind.Sequential)]
  public struct CONSOLE_SCREEN_BUFFER_INFO {
    public COORD dwSize;
    public COORD dwCursorPosition;
    public short wAttributes;
    public SMALL_RECT srWindow;
    public COORD dwMaximumWindowSize;
  }

  [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
  static extern IntPtr CreateFileW(string n, uint a, uint s, IntPtr sa, uint c, uint f, IntPtr t);
  [DllImport("kernel32.dll", SetLastError=true)]
  static extern bool CloseHandle(IntPtr h);
  [DllImport("kernel32.dll")]
  static extern bool FreeConsole();
  [DllImport("kernel32.dll", SetLastError=true)]
  static extern bool AttachConsole(uint pid);
  [DllImport("kernel32.dll", SetLastError=true)]
  static extern bool WriteConsoleInputW(IntPtr h, INPUT_RECORD[] r, uint n, out uint w);
  [DllImport("kernel32.dll", SetLastError=true)]
  static extern bool GetConsoleScreenBufferInfo(IntPtr h, out CONSOLE_SCREEN_BUFFER_INFO info);
  [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
  static extern bool ReadConsoleOutputCharacterW(IntPtr h, [Out] char[] buf, uint len, COORD pos, out uint read);

  public static void Attach(uint pid) {
    FreeConsole();
    if (!AttachConsole(pid))
      throw new Exception("AttachConsole(" + pid + ") failed: " + Marshal.GetLastWin32Error());
  }

  public static void Send(string text) {
    if (string.IsNullOrEmpty(text)) return;
    IntPtr h = CreateFileW("CONIN$", 0xC0000000u, 3u, IntPtr.Zero, 3u, 0u, IntPtr.Zero);
    if (h == new IntPtr(-1))
      throw new Exception("CONIN$ open failed: " + Marshal.GetLastWin32Error());
    try {
      int offset = 0;
      while (offset < text.Length) {
        int len = Math.Min(64, text.Length - offset);
        if (len == 64 && offset + len < text.Length && char.IsHighSurrogate(text[offset + len - 1])) {
          len--;
        }
        var recs = new INPUT_RECORD[len * 2];
        for (int i = 0; i < len; i++) {
          char c = text[offset + i];
          short vk = (short)(c == '\r' ? 0x0D : (c == '\x1b' ? 0x1B : 0));
          for (int d = 0; d < 2; d++) {
            var r = new INPUT_RECORD();
            r.EventType = 1;
            r.KeyEvent.bKeyDown = d == 0 ? 1 : 0;
            r.KeyEvent.wRepeatCount = 1;
            r.KeyEvent.wVirtualKeyCode = vk;
            r.KeyEvent.UnicodeChar = c;
            recs[i * 2 + d] = r;
          }
        }
        uint w;
        if (!WriteConsoleInputW(h, recs, (uint)recs.Length, out w))
          throw new Exception("WriteConsoleInput failed: " + Marshal.GetLastWin32Error());
        if (w != (uint)recs.Length)
          throw new Exception("WriteConsoleInput short write: " + w + "/" + recs.Length);
        offset += len;
        if (offset < text.Length) Thread.Sleep(15);
      }
    } finally {
      CloseHandle(h);
    }
  }

  public static string ReadScreen() {
    IntPtr h = CreateFileW("CONOUT$", 0x80000000u, 3u, IntPtr.Zero, 3u, 0u, IntPtr.Zero);
    if (h == new IntPtr(-1)) return "";
    try {
      CONSOLE_SCREEN_BUFFER_INFO info;
      if (!GetConsoleScreenBufferInfo(h, out info) || info.dwSize.X <= 0) return "";
      int width = info.dwSize.X;
      int top = Math.Max(0, (int)info.srWindow.Top);
      int bot = Math.Max(top, (int)info.srWindow.Bottom);
      var rows = new List<string>(bot - top + 1);
      var buf = new char[width];
      for (int y = top; y <= bot; y++) {
        var pos = new COORD();
        pos.X = 0;
        pos.Y = (short)y;
        uint r;
        if (!ReadConsoleOutputCharacterW(h, buf, (uint)width, pos, out r)) break;
        int take = (int)Math.Min((uint)width, r);
        rows.Add(new string(buf, 0, take).TrimEnd());
      }
      return string.Join("\n", rows);
    } finally {
      CloseHandle(h);
    }
  }
}
'@

function Get-CharCount([string]$s, [char]$ch) {
  $cnt = 0
  foreach ($c in $s.ToCharArray()) {
    if ($c -eq $ch) { $cnt++ }
  }
  return $cnt
}

function Normalize-Ws([string]$s) {
  if ([string]::IsNullOrEmpty($s)) { return '' }
  $t = $s.Replace([char]0x00A0, ' ')
  return [regex]::Replace($t, '\s+', ' ').Trim()
}

function Get-PromptInfo([string]$scr, [string]$kind, [string]$preBox, [string]$needle) {
  if ([string]::IsNullOrWhiteSpace($scr)) {
    return [PSCustomObject]@{ State = 'unavailable'; Box = '' }
  }
  $lines = @($scr -split "`n")
  $nonEmpty = @($lines | Where-Object { $_.Trim().Length -gt 0 })
  if ($nonEmpty.Count -eq 0) {
    return [PSCustomObject]@{ State = 'unavailable'; Box = '' }
  }

  $tail25Start = [Math]::Max(0, $nonEmpty.Count - 25)
  $tail25 = ($nonEmpty[$tail25Start..($nonEmpty.Count - 1)] -join "`n")
  $tail6Start = [Math]::Max(0, $nonEmpty.Count - 6)
  $tail6 = ($nonEmpty[$tail6Start..($nonEmpty.Count - 1)] -join "`n")
  $ruleChar = [char]0x2500  # ─
  $headerRe = '(?i)Out of AI credits|Quota limit reached|Upgrade to keep going'
  $optRe = 'Add AI credits|Use AI credits|Upgrade your plan|Not now|Wait until quota resets'
  $modalHintRe = '(?i)esc\s+(?:to\s+)?dismiss|enter/esc\s+dismiss|enter\s+to\s+confirm|enter\s+confirm|enter\s+select|esc\s+to\s+cancel|to\s+navigate|↑/↓\s+navigate|esc\s+close'
  $hasLiveBoxBelowOpt = $false
  $optLineIdx = -1
  for ($idx = $lines.Count - 1; $idx -ge [Math]::Max(0, $lines.Count - 45); $idx--) {
    if ($lines[$idx] -match $optRe) { $optLineIdx = $idx; break }
  }
  if ($optLineIdx -ge 0) {
    $rIdx = @()
    for ($idx = 0; $idx -lt $lines.Count; $idx++) {
      if ((Get-CharCount $lines[$idx] $ruleChar) -ge 20) { $rIdx += $idx }
    }
    if ($rIdx.Count -ge 2) {
      $minK = [Math]::Max(0, $rIdx.Count - 4)
      for ($k = $rIdx.Count - 2; $k -ge $minK; $k--) {
        if ($rIdx[$k] -gt $optLineIdx) {
          $rawBox = ($lines[($rIdx[$k] + 1)..($rIdx[$k + 1] - 1)] -join "`n").Replace([char]0x00A0, ' ').TrimStart()
          if ($rawBox.StartsWith('>')) { $hasLiveBoxBelowOpt = $true; break }
        }
      }
    }
  }
  $ruleIdxAll = @()
  for ($idx = 0; $idx -lt $lines.Count; $idx++) {
    if ((Get-CharCount $lines[$idx] $ruleChar) -ge 20) { $ruleIdxAll += $idx }
  }
  $hdrMatches = [regex]::Matches($tail25, $headerRe)
  $afterHdr = if ($hdrMatches.Count -gt 0) { $tail25.Substring($hdrMatches[$hdrMatches.Count - 1].Index) } else { '' }
  if ($kind -eq 'agy' -and $afterHdr -and ($afterHdr -match $optRe) -and ($afterHdr -notmatch '(?i)Allow once|Always allow|Do you trust the contents of this') -and (($tail6 -match $modalHintRe) -or (-not $hasLiveBoxBelowOpt))) {
    return [PSCustomObject]@{ State = 'limit_options'; Box = '' }
  }

  $tail60Start = [Math]::Max(0, $nonEmpty.Count - 60)
  $tail60 = ($nonEmpty[$tail60Start..($nonEmpty.Count - 1)] -join "`n")
  $escCloseRe = '(?i)esc\s+(?:to\s+)?close'
  $usageBodyRe = '(?i)Weekly Limit Remaining|Five Hour Limit Remaining|Models within this group:|Within each group, models share|Models & Quota|Remaining AI Credits|GEMINI MODELS|CLAUDE AND GPT MODELS'
  $usageScrollRe = '(?i)pgup/pgdown\s+Page|ctrl\+home\s+Top|ctrl\+end\s+Bottom'
  $usageExcludeRe = '(?i)Allow once|Always allow|Do you trust the contents of this|No, deny tool call|Yes, grant permission'
  $usageFooterExcludeRe = '(?i)enter\s+(?:to\s+)?(?:select|confirm|continue)|tab to amend|esc\s+to\s+cancel'
  if ($kind -eq 'agy' -and ($tail6 -match $escCloseRe) -and ($tail6 -notmatch $usageFooterExcludeRe) -and ($tail25 -notmatch $usageExcludeRe) -and (($tail6 -match $usageScrollRe) -or ($tail60 -match $usageBodyRe))) {
    $escCloseIdx = -1
    for ($idx = $lines.Count - 1; $idx -ge [Math]::Max(0, $lines.Count - 15); $idx--) {
      if ($lines[$idx] -match $escCloseRe) { $escCloseIdx = $idx; break }
    }
    $hasLiveBoxBelowClose = $false
    if ($escCloseIdx -ge 0 -and $ruleIdxAll.Count -ge 2) {
      $minK = [Math]::Max(0, $ruleIdxAll.Count - 4)
      for ($k = $ruleIdxAll.Count - 2; $k -ge $minK; $k--) {
        if ($ruleIdxAll[$k] -gt $escCloseIdx) {
          $rawBox = ($lines[($ruleIdxAll[$k] + 1)..($ruleIdxAll[$k + 1] - 1)] -join "`n").Replace([char]0x00A0, ' ').TrimStart()
          if ($rawBox.StartsWith('>')) { $hasLiveBoxBelowClose = $true; break }
        }
      }
    }
    if (-not $hasLiveBoxBelowClose) {
      return [PSCustomObject]@{ State = 'usage_panel'; Box = '' }
    }
  }

  $tailStart = [Math]::Max(0, $nonEmpty.Count - 4)
  $footer = ($nonEmpty[$tailStart..($nonEmpty.Count - 1)] -join "`n")
  if ($footer -match '(?i)Enter to select|Enter to confirm|Esc to cancel|Esc to dismiss|Esc to close|esc dismiss|esc to dismiss|enter/esc dismiss|esc Close|enter confirm|Enter to continue|to navigate|Tab to amend|Do you trust the contents of this') {
    return [PSCustomObject]@{ State = 'dialog'; Box = '' }
  }
  if ($kind -ne 'claude' -and $kind -ne 'agy') {
    return [PSCustomObject]@{ State = 'ready'; Box = '' }
  }

  $boxNorm = ''

  if ($kind -eq 'claude') {
    $barChar = [char]0x2594  # ▔
    for ($i = 0; $i -lt ($lines.Count - 1); $i++) {
      if ((Get-CharCount $lines[$i] $barChar) -ge 20) {
        $hdr = $lines[$i + 1]
        if ($hdr -match 'Settings' -and $hdr -match 'Status' -and $hdr -match 'Config' -and $hdr -match 'Usage' -and $hdr -match 'Stats') {
          return [PSCustomObject]@{ State = 'settings'; Box = '' }
        }
      }
    }
    $ruleIdx = @()
    for ($i = 0; $i -lt $lines.Count; $i++) {
      if ((Get-CharCount $lines[$i] $ruleChar) -ge 20) { $ruleIdx += $i }
    }
    if ($ruleIdx.Count -lt 2) {
      return [PSCustomObject]@{ State = 'unknown'; Box = '' }
    }
    $s = $ruleIdx[$ruleIdx.Count - 2] + 1
    $e = $ruleIdx[$ruleIdx.Count - 1] - 1
    $box = if ($e -ge $s) { ($lines[$s..$e] -join "`n") } else { '' }
    $box = $box.Replace([char]0x00A0, ' ').TrimStart()
    if ($box.Length -gt 0 -and $box[0] -eq [char]0x276F) {
      $box = $box.Substring(1)
    }
    $boxNorm = Normalize-Ws $box
  } else {
    $ruleIdx = @()
    for ($i = 0; $i -lt $lines.Count; $i++) {
      if ((Get-CharCount $lines[$i] $ruleChar) -ge 20) { $ruleIdx += $i }
    }
    if ($ruleIdx.Count -lt 2) {
      return [PSCustomObject]@{ State = 'unknown'; Box = '' }
    }
    $found = $false
    $rawFound = ''
    $minK = [Math]::Max(0, $ruleIdx.Count - 4)
    for ($k = $ruleIdx.Count - 2; $k -ge $minK; $k--) {
      $s = $ruleIdx[$k] + 1
      $e = $ruleIdx[$k + 1] - 1
      $raw = if ($e -ge $s) { ($lines[$s..$e] -join "`n") } else { '' }
      $raw = $raw.Replace([char]0x00A0, ' ').TrimStart()
      if ($raw.Length -gt 0 -and $raw[0] -eq '>') {
        $found = $true
        $rawFound = $raw.Substring(1)
        break
      }
    }
    if (-not $found) {
      return [PSCustomObject]@{ State = 'unknown'; Box = '' }
    }
    $boxNorm = Normalize-Ws $rawFound
  }

  if ($boxNorm.Length -eq 0) {
    return [PSCustomObject]@{ State = 'empty'; Box = '' }
  }
  if ($kind -eq 'agy' -and $boxNorm -match '^/credits(\s|$)') {
    return [PSCustomObject]@{ State = 'prefill_credits'; Box = $boxNorm }
  }
  $looksSentMsg = (
    ($boxNorm -match '^\[from ') -or
    ($boxNorm -match '\[Pasted') -or
    ($needle.Length -ge 8 -and $boxNorm.Contains($needle))
  )
  $isPlaceholder = (-not $looksSentMsg) -and (
    ($boxNorm -match '^(Auto mode:|Plan mode:|Default mode:|Ask anything|Type your message|Send a message)') -or
    ($preBox.Length -gt 0 -and $boxNorm -eq $preBox -and -not ($preBox -match '^\[from ' -or $preBox -match '\[Pasted'))
  )
  if ($isPlaceholder) {
    return [PSCustomObject]@{ State = 'empty'; Box = $boxNorm }
  }
  return [PSCustomObject]@{ State = 'text'; Box = $boxNorm }
}

if ($env:BRIDGE_SELFTEST -eq '1') {
  $r = [string]::new([char]0x2500, 30)
  $b = [string]::new([char]0x2594, 30)
  $pPrompt = [char]0x276F
  function Assert-State([string]$name, $info, [string]$want) {
    if ($info.State -ne $want) {
      throw "SELFTEST FAIL [$name]: got $($info.State) want $want (box=$($info.Box))"
    }
  }
  Assert-State 'claude-empty' (Get-PromptInfo "Header`n$r`n$pPrompt `n$r`n  auto mode on" 'claude' '' '') 'empty'
  Assert-State 'claude-text' (Get-PromptInfo "Header`n$r`n$pPrompt [from a] hi`n$r`n" 'claude' '' '[from a] hi') 'text'
  Assert-State 'claude-dialog' (Get-PromptInfo "Header`n$r`n$pPrompt 1. Yes`nEnter to select · Esc to cancel" 'claude' '' '') 'dialog'
  Assert-State 'claude-settings' (Get-PromptInfo "$b`nSettings  Status  Config  Usage  Stats`nfoo" 'claude' '' '') 'settings'
  $cPh = Get-PromptInfo "Header`n$r`n$pPrompt Type your message...`n$r" 'claude' 'Type your message...' '[from x] ok'
  Assert-State 'claude-prebox-placeholder' $cPh 'empty'

  Assert-State 'agy-empty' (Get-PromptInfo "Done`n$r`n>`n$r`n? for shortcuts" 'agy' '' '') 'empty'
  $aAuto = "Mode`n$r`n> Auto mode: edits & safe commands auto-approved (shift+tab to cycle)`n$r`n? for shortcuts"
  Assert-State 'agy-auto-placeholder' (Get-PromptInfo $aAuto 'agy' '' '') 'empty'
  $aAutoPre = Get-PromptInfo $aAuto 'agy' 'Auto mode: edits & safe commands auto-approved (shift+tab to cycle)' '[from a] hello'
  Assert-State 'agy-auto-prebox' $aAutoPre 'empty'
  $aTask = "History`n$r`n>`n$r`n  ● [16:59:02] python3 train.py running`n$r`n? for shortcuts"
  Assert-State 'agy-running-task-empty' (Get-PromptInfo $aTask 'agy' '' '') 'empty'
  $aTaskText = "History`n$r`n> [from agy:3641] [R148A 100m PROGRESS] CPU training alive`n$r`n  ● [16:59:02] python3 train.py running`n$r`n? for shortcuts"
  Assert-State 'agy-running-task-text' (Get-PromptInfo $aTaskText 'agy' '' '[from agy:3641]') 'text'
  $aWrap = "History`n$r`n> [from agy:3641] line one`n  wrapped continuation line`n$r`n? for shortcuts"
  Assert-State 'agy-multiline-text' (Get-PromptInfo $aWrap 'agy' '' '[from agy:3641]') 'text'
  $aScrolled = "Log output`n$r`n  ● [17:11:43] set -o pipefail; python3 run.py running`n$r`n? for shortcuts"
  Assert-State 'agy-scrolled-off-unknown' (Get-PromptInfo $aScrolled 'agy' '' '') 'unknown'
  $aDlg = "Tool confirmation`n$r`n> Allow once`nEnter to confirm · Esc to cancel"
  Assert-State 'agy-dialog' (Get-PromptInfo $aDlg 'agy' '' '') 'dialog'
  $aLim1 = "Out of AI credits`n> Add AI credits`n  Not now  Wait until quota resets`nesc dismiss"
  Assert-State 'agy-limit-options-out-of-credits' (Get-PromptInfo $aLim1 'agy' '' '') 'limit_options'
  $aLim2 = "Quota limit reached`nUpgrade your plan`nNot now`nenter confirm · esc to dismiss"
  Assert-State 'agy-limit-options-quota-reached' (Get-PromptInfo $aLim2 'agy' '' '') 'limit_options'
  $aCred = "Error ID: abc`n$r`n> /credits`n$r`n? for shortcuts"
  Assert-State 'agy-prefill-credits' (Get-PromptInfo $aCred 'agy' '' '') 'prefill_credits'
  $aEscDismiss = "Some panel`n$r`nesc to dismiss"
  Assert-State 'agy-modal-esc-dismiss' (Get-PromptInfo $aEscDismiss 'agy' '' '') 'dialog'
  $aEscClose = "Usage panel`n$r`nesc Close"
  Assert-State 'agy-modal-esc-close' (Get-PromptInfo $aEscClose 'agy' '' '') 'dialog'
  $aUsage = "GEMINI MODELS`n  Models within this group: Gemini 4 Neon, Gemini 4 Hydrogen`n  Weekly Limit Remaining`n    [░░░░░░░░] 12.00%`n  Five Hour Limit Remaining`n    Disabled: You have hit your weekly limit`n  Within each group, models share a weekly limit and a 5-hour limit.`n  ↑/↓ Scroll · pgup/pgdown Page · ctrl+end Bottom · ctrl+home Top · esc Close`n? for shortcuts   auto · Gemini 4 Hydrogen (High) · high  ● STOPPED  e1 executor"
  Assert-State 'agy-usage-panel-full' (Get-PromptInfo $aUsage 'agy' '' '') 'usage_panel'
  $aUsageNarrow = "CLAUDE AND GPT MODELS`n  Weekly Limit Remaining 0.00%`n  ↑/↓ Scroll · pgup/pgdown Page`n  ctrl+end Bottom · ctrl+home Top`n  esc Close`n? for shortcuts  STOPPED"
  Assert-State 'agy-usage-panel-narrow' (Get-PromptInfo $aUsageNarrow 'agy' '' '') 'usage_panel'
  $aUsageQuotaPage = "Models & Quota`n  Remaining AI Credits: 100`n$r`n  esc Close"
  Assert-State 'agy-usage-panel-models-quota' (Get-PromptInfo $aUsageQuotaPage 'agy' '' '') 'usage_panel'
  $aUsagePerm = "GEMINI MODELS`n  Weekly Limit Remaining 0.00%`nAllow once`nAlways allow`n  ↑/↓ Scroll · pgup/pgdown Page · ctrl+end Bottom · ctrl+home Top · esc Close"
  Assert-State 'agy-usage-perm-dialog' (Get-PromptInfo $aUsagePerm 'agy' '' '') 'dialog'
  $aUsageHist = "GEMINI MODELS`n  Weekly Limit Remaining 0.00%`n  ↑/↓ Scroll · pgup/pgdown Page · ctrl+end Bottom · ctrl+home Top · esc Close`n$r`n>`n$r`n? for shortcuts"
  Assert-State 'agy-usage-scrolled-history' (Get-PromptInfo $aUsageHist 'agy' '' '') 'empty'
  $aPostBanner = "⚠ Your AI credits balance is too low to continue.`nAdd AI credits:`nhttps://antigravity.google/g1-credits?utm_source=antigravity`nargon_insufficient_credits_add_credits&email=test%40example.com`nError ID: 9fc538d6-ace5-4da3-8004-7a674203ab6a-2162-2008`n$r`n>`n$r`n? for shortcuts"
  Assert-State 'agy-post-credits-banner-empty' (Get-PromptInfo $aPostBanner 'agy' '' '') 'empty'

  Write-Output 'CONIN_SELFTEST:PASS'
  exit 0
}

$parent = (Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId
if ((Get-Process -Id $parent).ProcessName -ne 'wsl') { throw "parent $parent is not wsl.exe" }
[ConIn]::Attach([uint32]$parent)

if ($env:BRIDGE_READ_ONLY -eq '1') {
  Write-Output ([ConIn]::ReadScreen())
  exit 0
}

$targetKind = if ($env:BRIDGE_TARGET_KIND) { $env:BRIDGE_TARGET_KIND.ToLowerInvariant() } elseif ($env:BRIDGE_IS_CLAUDE -eq '1') { 'claude' } else { 'other' }
$isClaude = ($targetKind -eq 'claude')
$isAgy = ($targetKind -eq 'agy')
$forceSend = ($env:BRIDGE_FORCE_SEND -eq '1')
$noAutoEsc = ($env:BRIDGE_NO_AUTO_ESC -eq '1')
$poll = if ($env:BRIDGE_PROMPT_POLL_SECS) { [int]$env:BRIDGE_PROMPT_POLL_SECS } else { 5 }
$waitMax = if ($env:BRIDGE_PROMPT_WAIT_SECS) { [int]$env:BRIDGE_PROMPT_WAIT_SECS } else { 60 }
$panelNote = ''
$st = 'unavailable'
$preBox = ''

$msgText = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:BRIDGE_B64))
$normMsg = Normalize-Ws $msgText
$needle = if ($normMsg.Length -ge 8) { $normMsg.Substring(0, [Math]::Min(24, $normMsg.Length)) } else { $normMsg }

if (-not $forceSend) {
  $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
  $st = $initInfo.State
  if ($isClaude -and $st -eq 'settings' -and -not $noAutoEsc) {
    $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
    $st = $initInfo.State
    if ($st -eq 'settings') {
      [ConIn]::Send("$([char]27)$([char]27)")
      Start-Sleep -Milliseconds 1500
      $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
      $st = $initInfo.State
      if ($st -eq 'empty' -or $st -eq 'text') { $panelNote = '_closed_panel' }
    }
  }
  $elapsed = 0
  if ($isClaude) {
    while (($st -eq 'dialog' -or $st -eq 'unknown' -or $st -eq 'settings') -and $elapsed -lt $waitMax) {
      Start-Sleep -Seconds $poll
      $elapsed += $poll
      $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
      $st = $initInfo.State
    }
    if ($st -eq 'dialog' -or $st -eq 'unknown' -or $st -eq 'settings') {
      Write-Output "BRIDGE_STATUS:not_at_prompt:$st"
      exit 0
    }
  } else {
    if ($isAgy -and $st -eq 'usage_panel' -and -not $noAutoEsc) {
      [ConIn]::Send("$([char]27)")
      Start-Sleep -Milliseconds 600
      $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
      $st = $initInfo.State
      if ($st -eq 'empty' -or $st -eq 'text' -or $st -eq 'limit_options' -or $st -eq 'prefill_credits') { $panelNote = '_closed_usage_panel' }
    }
    if ($isAgy -and $st -eq 'limit_options' -and -not $noAutoEsc) {
      [ConIn]::Send("$([char]27)")
      Start-Sleep -Milliseconds 600
      $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
      $st = $initInfo.State
      if ($st -eq 'empty' -or $st -eq 'text' -or $st -eq 'prefill_credits') { $panelNote += '_closed_limit_panel' }
    }
    if ($isAgy -and $st -eq 'prefill_credits' -and -not $noAutoEsc) {
      [ConIn]::Send("$([char]21)")
      Start-Sleep -Milliseconds 300
      $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
      $st = $initInfo.State
      if ($st -eq 'empty') { $panelNote += '_cleared_credits' }
    }
    while (($st -eq 'dialog' -or $st -eq 'usage_panel' -or $st -eq 'limit_options' -or $st -eq 'prefill_credits') -and $elapsed -lt $waitMax) {
      Start-Sleep -Seconds $poll
      $elapsed += $poll
      $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
      $st = $initInfo.State
      if ($isAgy -and $st -eq 'usage_panel' -and -not $noAutoEsc) {
        [ConIn]::Send("$([char]27)")
        Start-Sleep -Milliseconds 600
        $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
        $st = $initInfo.State
        if ($st -eq 'empty' -or $st -eq 'text' -or $st -eq 'limit_options' -or $st -eq 'prefill_credits') { $panelNote = '_closed_usage_panel' }
      }
      if ($isAgy -and $st -eq 'limit_options' -and -not $noAutoEsc) {
        [ConIn]::Send("$([char]27)")
        Start-Sleep -Milliseconds 600
        $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
        $st = $initInfo.State
        if ($st -eq 'empty' -or $st -eq 'text' -or $st -eq 'prefill_credits') { $panelNote += '_closed_limit_panel' }
      }
      if ($isAgy -and $st -eq 'prefill_credits' -and -not $noAutoEsc) {
        [ConIn]::Send("$([char]21)")
        Start-Sleep -Milliseconds 300
        $initInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind '' ''
        $st = $initInfo.State
        if ($st -eq 'empty') { $panelNote += '_cleared_credits' }
      }
    }
    if ($st -eq 'dialog' -or $st -eq 'usage_panel' -or $st -eq 'limit_options' -or $st -eq 'prefill_credits') {
      Write-Output "BRIDGE_STATUS:not_at_prompt:$st"
      exit 0
    }
  }
  if ($initInfo.State -eq 'empty' -or $initInfo.State -eq 'text') {
    $preBox = $initInfo.Box
  }
}

[ConIn]::Send($msgText)
if ($env:BRIDGE_SUBMIT -ne '1') {
  Write-Output "BRIDGE_STATUS:ok$panelNote"
  exit 0
}

if (($isClaude -or $isAgy) -and $st -ne 'unavailable' -and -not $forceSend) {
  Start-Sleep -Milliseconds $(if ($isClaude) { 1500 } else { 400 })
  for ($attempt = 1; $attempt -le 4; $attempt++) {
    [ConIn]::Send("`r")
    Start-Sleep -Milliseconds $(if ($isClaude) { 600 } else { 500 })
    $postInfo = Get-PromptInfo ([ConIn]::ReadScreen()) $targetKind $preBox $needle
    $pst = $postInfo.State
    if ($pst -eq 'empty') {
      Write-Output "BRIDGE_STATUS:ok$panelNote"
      exit 0
    }
    if ($pst -eq 'dialog' -or $pst -eq 'usage_panel' -or $pst -eq 'limit_options' -or $pst -eq 'prefill_credits') {
      Write-Output "BRIDGE_STATUS:unsubmitted_dialog$panelNote"
      exit 0
    }
    if ($pst -eq 'unknown' -or $pst -eq 'unavailable') {
      if ($attempt -eq 1) {
        Start-Sleep -Milliseconds $(if ($isClaude) { 1400 } else { 1000 })
        [ConIn]::Send("`r")
      }
      Write-Output "BRIDGE_STATUS:ok_unverified$panelNote"
      exit 0
    }
    if ($pst -eq 'text' -and $attempt -lt 4) {
      if ($isClaude) {
        Start-Sleep -Milliseconds 1400
      } else {
        $waitMs = switch ($attempt) { 1 { 1000 } 2 { 1500 } default { 2000 } }
        Start-Sleep -Milliseconds $waitMs
      }
    }
  }
  Write-Output "BRIDGE_STATUS:unsubmitted$panelNote"
  exit 0
}

Start-Sleep -Milliseconds 1500; [ConIn]::Send("`r")
Start-Sleep -Milliseconds 2000; [ConIn]::Send("`r")
Write-Output "BRIDGE_STATUS:ok$panelNote"
