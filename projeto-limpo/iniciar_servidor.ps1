Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$scriptDir = $PSScriptRoot

$form = New-Object System.Windows.Forms.Form
$form.Text = "Garry's Mod - Playtest"
$form.ClientSize = New-Object System.Drawing.Size(420, 280)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.TopMost = $true

$label = New-Object System.Windows.Forms.Label
$label.Text = "Como deseja iniciar o servidor?"
$label.AutoSize = $true
$label.Location = New-Object System.Drawing.Point(20, 20)
$form.Controls.Add($label)

$label2 = New-Object System.Windows.Forms.Label
$label2.Text = "Interface abre a janela grafica. Console abre apenas o terminal."
$label2.AutoSize = $true
$label2.Location = New-Object System.Drawing.Point(20, 48)
$form.Controls.Add($label2)

$btnUi = New-Object System.Windows.Forms.Button
$btnUi.Text = "Interface (start_ui.bat)"
$btnUi.Size = New-Object System.Drawing.Size(180, 40)
$btnUi.Location = New-Object System.Drawing.Point(20, 85)
$btnUi.DialogResult = [System.Windows.Forms.DialogResult]::Yes
$form.Controls.Add($btnUi)

$btnConsole = New-Object System.Windows.Forms.Button
$btnConsole.Text = "Console (start.bat)"
$btnConsole.Size = New-Object System.Drawing.Size(180, 40)
$btnConsole.Location = New-Object System.Drawing.Point(220, 85)
$btnConsole.DialogResult = [System.Windows.Forms.DialogResult]::No
$form.Controls.Add($btnConsole)

$btnDownload = New-Object System.Windows.Forms.Button
$btnDownload.Text = "Baixar / atualizar addons (baixar_addons.bat)"
$btnDownload.Size = New-Object System.Drawing.Size(380, 40)
$btnDownload.Location = New-Object System.Drawing.Point(20, 130)
$btnDownload.DialogResult = [System.Windows.Forms.DialogResult]::Abort
$form.Controls.Add($btnDownload)

$btnMods = New-Object System.Windows.Forms.Button
$btnMods.Text = "Mods do servidor (lista de addons)"
$btnMods.Size = New-Object System.Drawing.Size(380, 40)
$btnMods.Location = New-Object System.Drawing.Point(20, 175)
$btnMods.DialogResult = [System.Windows.Forms.DialogResult]::Retry
$form.Controls.Add($btnMods)

$btnCancel = New-Object System.Windows.Forms.Button
$btnCancel.Text = "Cancelar"
$btnCancel.Size = New-Object System.Drawing.Size(100, 30)
$btnCancel.Location = New-Object System.Drawing.Point(160, 230)
$btnCancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
$form.Controls.Add($btnCancel)

$form.AcceptButton = $btnUi
$form.CancelButton = $btnCancel

$result = $form.ShowDialog()

$file = $null
if ($result -eq [System.Windows.Forms.DialogResult]::Yes) {
    $file = Join-Path $scriptDir 'start_ui.bat'
}
elseif ($result -eq [System.Windows.Forms.DialogResult]::No) {
    $file = Join-Path $scriptDir 'start.bat'
}
elseif ($result -eq [System.Windows.Forms.DialogResult]::Abort) {
    $file = Join-Path $scriptDir 'baixar_addons.bat'
}
elseif ($result -eq [System.Windows.Forms.DialogResult]::Retry) {
    $file = Join-Path $scriptDir 'mods_do_servidor.bat'
}

if ($file) {
    if (Test-Path $file) {
        Start-Process -FilePath $file
    }
    else {
        [System.Windows.Forms.MessageBox]::Show("Arquivo nao encontrado: $file", "GMod - Playtest", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Warning) | Out-Null
    }
}
