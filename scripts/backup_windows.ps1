param([switch]$SmokeCheck, [string]$PythonExecutable = '', [int]$LocalPort = 8000, [switch]$PasswordReset)
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
if ($SmokeCheck) { Write-Output 'Windows Forms available'; exit 0 }
[System.Windows.Forms.Application]::EnableVisualStyles()
$appRoot = Split-Path -Parent $PSScriptRoot
$packageRoot = Split-Path -Parent $appRoot
$python = if ($PythonExecutable) { $PythonExecutable } else { Join-Path $packageRoot 'runtime\python.exe' }
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    [System.Windows.Forms.MessageBox]::Show('缺少随包 Python 运行时。', '无法打开数据管理') | Out-Null
    exit 1
}
$script:pending = $null
function Show-Info([string]$message) {
    [void][System.Windows.Forms.MessageBox]::Show($form, $message, 'BBLife 数据管理', 'OK', 'Information')
}
function Show-Error([string]$message) {
    [void][System.Windows.Forms.MessageBox]::Show($form, $message, 'BBLife 数据管理', 'OK', 'Error')
}
function Refresh-State {
    try {
        if ($PasswordReset) {
            $output = & $python -B (Join-Path $PSScriptRoot 'reset_local_password.py') --accounts 2>$null
            if ($LASTEXITCODE -ne 0) { throw 'account permission check failed' }
            $selectedAccount = $accountsCombo.Text
            $accountsCombo.Items.Clear()
            foreach ($name in @(($output -join "`n") | ConvertFrom-Json)) { [void]$accountsCombo.Items.Add([string]$name) }
            if ($accountsCombo.Items.Contains($selectedAccount)) { $accountsCombo.SelectedItem = $selectedAccount }
            elseif ($accountsCombo.Items.Count -gt 0) { $accountsCombo.SelectedIndex = 0 }
            $exportButton.Enabled = $accountsCombo.Items.Count -gt 0
            if (-not $exportButton.Enabled) { $status.Text = '没有可重置的普通本地账户。' }
            return
        }
        $output = & $python -B (Join-Path $PSScriptRoot 'local_data.py') --status 2>$null
        if ($LASTEXITCODE -ne 0) { throw 'status unavailable' }
        $state = ($output -join "`n") | ConvertFrom-Json
        $exportButton.Enabled = [bool]$state.can_export
        $importButton.Enabled = $true
        $undoButton.Enabled = [bool]$state.can_undo
    } catch {
        $status.Text = if ($PasswordReset) { '无法读取账户。请使用拥有该数据文件的 Windows 账户运行。' } else { '无法识别当前数据，请检查启动记录；原数据保持不变。' }
        $exportButton.Enabled = $false; $importButton.Enabled = $false; $undoButton.Enabled = $false
    }
}
function Native-Argument([string]$value) {
    '"' + ($value -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"'
}
function Start-Tool([string[]]$toolArgs, [string]$message, [scriptblock]$completed, [string]$toolName = 'local_data.py', [string]$payload = '') {
    if ($script:pending) { return }
    $exportButton.Enabled = $false; $importButton.Enabled = $false; $undoButton.Enabled = $false
    $status.Text = $message
    $progress.Visible = $true; $progress.MarqueeAnimationSpeed = 25
    $form.UseWaitCursor = $true
    $process = New-Object System.Diagnostics.Process
    $process.StartInfo.FileName = $python
    $arguments = @('-B', (Join-Path $PSScriptRoot $toolName), '--progress', '--port', [string]$LocalPort) + $toolArgs
    $process.StartInfo.Arguments = ($arguments | ForEach-Object { Native-Argument $_ }) -join ' '
    $process.StartInfo.UseShellExecute = $false
    $process.StartInfo.CreateNoWindow = $true
    $process.StartInfo.RedirectStandardOutput = $true
    $process.StartInfo.RedirectStandardError = $true
    $process.StartInfo.RedirectStandardInput = [bool]$payload
    $encoding = New-Object System.Text.UTF8Encoding($false)
    $process.StartInfo.StandardOutputEncoding = $encoding
    $process.StartInfo.StandardErrorEncoding = $encoding
    $process.StartInfo.EnvironmentVariables['PYTHONIOENCODING'] = 'utf-8'
    try {
        [void]$process.Start()
        $inputTask = $null
        if ($payload) {
            $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
            $inputTask = $process.StandardInput.BaseStream.WriteAsync($bytes, 0, $bytes.Length)
        }
        $script:pending = [pscustomobject]@{Process=$process; Line=$process.StandardOutput.ReadLineAsync(); Error=$process.StandardError.ReadToEndAsync(); Complete=$completed; Maintenance=('--maintain' -in $toolArgs); Input=$inputTask}
        $timer.Start()
    } catch {
        $process.Dispose()
        $progress.Visible = $false; $form.UseWaitCursor = $false
        $status.Text = '操作未开始。'
        Refresh-State
        Show-Error '无法启动数据工具，请检查随包运行时。原数据保持不变。'
    }
}
function Confirm-Import {
    $confirm = New-Object System.Windows.Forms.Form
    $confirm.Text = '确认导入数据'; $confirm.ClientSize = New-Object System.Drawing.Size(480, 170)
    $confirm.StartPosition = 'CenterParent'; $confirm.FormBorderStyle = 'FixedDialog'
    $confirm.MaximizeBox = $false; $confirm.MinimizeBox = $false
    $label = New-Object System.Windows.Forms.Label
    $label.Text = '请先保存正在编辑的内容。确认后将自动关闭 BBLife 服务，再导入备份。当前数据会保留，如需返回可撤销上次导入。'
    $label.SetBounds(22, 22, 436, 64); $confirm.Controls.Add($label)
    $cancel = New-Object System.Windows.Forms.Button
    $cancel.Text = '取消'; $cancel.DialogResult = 'Cancel'; $cancel.SetBounds(240, 112, 92, 34)
    $accept = New-Object System.Windows.Forms.Button
    $accept.Text = '确认导入'; $accept.DialogResult = 'OK'; $accept.SetBounds(342, 112, 112, 34)
    $confirm.Controls.AddRange(@($cancel, $accept)); $confirm.AcceptButton = $accept; $confirm.CancelButton = $cancel
    try { return $confirm.ShowDialog($form) -eq 'OK' } finally { $confirm.Dispose() }
}
$form = New-Object System.Windows.Forms.Form
$form.Text = 'BBLife · 数据管理'; $form.ClientSize = New-Object System.Drawing.Size(620, 390)
$form.StartPosition = 'CenterScreen'; $form.FormBorderStyle = 'FixedDialog'; $form.MaximizeBox = $false
$intro = New-Object System.Windows.Forms.Label
$intro.Text = '轻松备份和恢复你的个人数据。'; $intro.SetBounds(22, 18, 576, 28); $form.Controls.Add($intro)
$exportButton = New-Object System.Windows.Forms.Button
$exportButton.Text = '导出数据'; $exportButton.SetBounds(22, 60, 150, 40)
$importButton = New-Object System.Windows.Forms.Button
$importButton.Text = '导入数据'; $importButton.SetBounds(22, 120, 150, 40)
$undoButton = New-Object System.Windows.Forms.Button
$undoButton.Text = '撤销上次导入'; $undoButton.SetBounds(22, 180, 150, 40)
$form.Controls.AddRange(@($exportButton, $importButton, $undoButton))
$descriptions = @('将当前数据保存为备份文件，方便日后恢复或更换电脑。', '从备份文件恢复数据，当前数据将自动保留。', '返回上次导入前的数据状态。')
for ($i = 0; $i -lt 3; $i++) {
    $label = New-Object System.Windows.Forms.Label
    $label.Visible = -not $PasswordReset; $label.Text = $descriptions[$i]; $label.SetBounds(190, (66 + 60 * $i), 404, 40); $form.Controls.Add($label)
}
$status = New-Object System.Windows.Forms.Label
$status.SetBounds(22, 240, 576, 26); $form.Controls.Add($status)
$progress = New-Object System.Windows.Forms.ProgressBar
$progress.Style = 'Marquee'; $progress.Visible = $false; $progress.SetBounds(22, 270, 576, 15); $form.Controls.Add($progress)
$footnote = New-Object System.Windows.Forms.Label
$footnote.Text = '请先保存内容。导出、导入或撤销时将自动关闭 BBLife 服务，完成后请重新启动。'; $footnote.SetBounds(22, 315, 576, 42); $form.Controls.Add($footnote)
if ($PasswordReset) {
    $form.Text = 'BBLife · 忘记密码'
    $intro.Text = '重置当前 Windows 用户数据中的本地账户密码。'
    $importButton.Visible = $false; $undoButton.Visible = $false
    $exportButton.Text = '重置密码'; $exportButton.SetBounds(22, 230, 150, 40)
    $status.SetBounds(190, 235, 404, 38); $progress.SetBounds(22, 285, 576, 15)
    $footnote.Text = '不显示原密码。确认后自动关闭 BBLife 服务，业务数据保持不变。'
    $accountsCombo = New-Object System.Windows.Forms.ComboBox
    $accountsCombo.DropDownStyle = 'DropDownList'; $accountsCombo.SetBounds(190, 60, 404, 28)
    $newPasswordField = New-Object System.Windows.Forms.TextBox
    $newPasswordField.UseSystemPasswordChar = $true; $newPasswordField.SetBounds(190, 120, 404, 28)
    $confirmationField = New-Object System.Windows.Forms.TextBox
    $confirmationField.UseSystemPasswordChar = $true; $confirmationField.SetBounds(190, 180, 404, 28)
    $form.Controls.AddRange(@($accountsCombo, $newPasswordField, $confirmationField))
    $names = @('本地账户', '新密码', '再次输入')
    for ($i = 0; $i -lt 3; $i++) {
        $label = New-Object System.Windows.Forms.Label
        $label.Text = $names[$i]; $label.SetBounds(22, (66 + 60 * $i), 150, 28); $form.Controls.Add($label)
    }
}
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 100
$timer.Add_Tick({
    $job = $script:pending
    if (-not $job) { return }
    if ($null -ne $job.Input -and $job.Input.IsCompleted) {
        try { $job.Input.GetAwaiter().GetResult(); $job.Process.StandardInput.Close() } catch { }
        $job.Input = $null
    }
    while ($null -ne $job.Line -and $job.Line.IsCompleted) {
        $line = $job.Line.GetAwaiter().GetResult()
        if ($null -eq $line) { $job.Line = $null; break }
        if ($line.StartsWith('BBLIFE_PHASE ')) { $status.Text = $line.Substring(13) + '…' }
        $job.Line = $job.Process.StandardOutput.ReadLineAsync()
    }
    if (-not $job.Process.HasExited -or $null -ne $job.Line -or -not $job.Error.IsCompleted) { return }
    $timer.Stop()
    $ok = $job.Process.ExitCode -eq 0
    $errorMessage = $job.Error.GetAwaiter().GetResult().Trim()
    $completed = $job.Complete
    $job.Process.Dispose(); $script:pending = $null
    $progress.MarqueeAnimationSpeed = 0; $progress.Visible = $false; $form.UseWaitCursor = $false
    $status.Text = if ($ok) { '操作完成。' } else { '操作未完成。' }
    Refresh-State
    if ($ok) { & $completed } elseif (-not $job.Maintenance) {
        if (-not $errorMessage) { $errorMessage = '操作未完成，请检查文件和路径权限。原数据未覆盖。' }
        Show-Error $errorMessage
    }
})
$exportButton.Add_Click({
    if ($script:pending) { return }
    if ($PasswordReset) {
        if (-not $accountsCombo.SelectedItem -or -not $newPasswordField.Text -or $newPasswordField.Text -cne $confirmationField.Text) {
            Show-Error '请选择账户，并输入两次一致的非空新密码。'; return
        }
        $answer = [System.Windows.Forms.MessageBox]::Show($form,
            '请先保存内容。确认后将关闭 BBLife 服务并重置所选账户密码；业务数据保持不变。', '确认重置密码', 'OKCancel', 'Question')
        if ($answer -ne 'OK') { return }
        $payload = @{username=[string]$accountsCombo.SelectedItem; password=$newPasswordField.Text; confirmation=$confirmationField.Text} | ConvertTo-Json -Compress
        Start-Tool -toolArgs @() -toolName 'reset_local_password.py' -payload $payload -message '正在重置密码…' -completed {
            Show-Info '密码已重置。请重新启动 BBLife，使用新密码登录。'
        }
        $newPasswordField.Clear(); $confirmationField.Clear(); $payload = $null
        return
    }
    $dialog = New-Object System.Windows.Forms.SaveFileDialog
    $dialog.Title = '导出 BBLife 数据'; $dialog.Filter = 'ZIP 数据 (*.zip)|*.zip'; $dialog.FileName = 'BBLife-data.zip'
    $dialog.OverwritePrompt = $false
    try {
        if ($dialog.ShowDialog($form) -ne 'OK') { return }
        $destination = $dialog.FileName
        if (Test-Path -LiteralPath $destination) { Show-Error '该文件已存在，请选择新的文件名。'; return }
        $answer = [System.Windows.Forms.MessageBox]::Show($form,
            '请先保存正在编辑的内容。确认后将自动关闭 BBLife 服务，再导出数据；完成后请重新启动。',
            '确认导出数据', 'OKCancel', 'Question')
        if ($answer -ne 'OK') { return }
        $script:exportDestination = $destination
        $complete = { Show-Info "导出完成：`n$script:exportDestination`n包含账户、已保存内容及界面设置。请重新启动 BBLife。" }
        Start-Tool -toolArgs @('--export', $destination) -message '正在导出…' -completed $complete
    } finally { $dialog.Dispose() }
})
$importButton.Add_Click({
    if ($script:pending) { return }
    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Title = '选择 BBLife 导出的数据'; $dialog.Filter = 'ZIP 数据 (*.zip)|*.zip'
    try {
        if ($dialog.ShowDialog($form) -ne 'OK' -or -not (Confirm-Import)) { return }
        Start-Tool -toolArgs @('--import-data', $dialog.FileName) -message '正在导入…' -completed {
            Show-Info '导入完成。请重新打开 BBLife，使用导入数据中的账户登录。如需返回，可点击“撤销上次导入”。'
            Start-Tool -toolArgs @('--maintain') -message '正在检查历史副本…' -completed {}
        }
    } finally { $dialog.Dispose() }
})
$undoButton.Add_Click({
    if ($script:pending) { return }
    $answer = [System.Windows.Forms.MessageBox]::Show($form,
        '请先保存正在编辑的内容。确认后将自动关闭 BBLife 服务，再返回上次导入前的数据。当前数据会保留，新增内容不会合并。',
        '撤销上次导入', 'OKCancel', 'Question')
    if ($answer -ne 'OK') { return }
    Start-Tool -toolArgs @('--undo') -message '正在撤销上次导入…' -completed {
        Show-Info '已切回上次导入前的数据。请重新打开 BBLife，使用该数据中的账户登录。'
    }
})
$form.Add_FormClosing({ param($sender, $event) if ($script:pending) { $event.Cancel = $true } })
$form.ShowInTaskbar = $true
$form.Add_Shown({
    $form.WindowState = 'Normal'
    $form.Activate()
    if (-not $PasswordReset) { Start-Tool -toolArgs @('--maintain') -message '正在检查历史副本…' -completed {} }
})
Refresh-State
try { [void]$form.ShowDialog() } finally { $timer.Dispose(); $form.Dispose() }
