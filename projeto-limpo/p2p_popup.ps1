param(
    [Parameter(Mandatory = $true)]
    [string]$Line
)

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class P2PPopupShow {
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
}
"@

$script:p2pLine = $Line

$script:p2pForm = New-Object System.Windows.Forms.Form
$form = $script:p2pForm
$form.Text = "GMod - P2P Connect"
$form.ClientSize = New-Object System.Drawing.Size(620, 160)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.TopMost = $true

$label = New-Object System.Windows.Forms.Label
$label.Text = "Comando pronto. Copie e cole no console do GMod:"
$label.AutoSize = $true
$label.Location = New-Object System.Drawing.Point(20, 18)
$form.Controls.Add($label)

$txt = New-Object System.Windows.Forms.TextBox
$txt.Text = $Line
$txt.ReadOnly = $true
$txt.Font = New-Object System.Drawing.Font("Consolas", 10)
$txt.Location = New-Object System.Drawing.Point(20, 50)
$txt.Size = New-Object System.Drawing.Size(580, 28)
$txt.BackColor = [System.Drawing.Color]::White
$form.Controls.Add($txt)
$script:p2pText = $txt

$btnCopy = New-Object System.Windows.Forms.Button
$btnCopy.Text = "Copiar"
$btnCopy.Size = New-Object System.Drawing.Size(100, 32)
$btnCopy.Location = New-Object System.Drawing.Point(20, 95)
$form.Controls.Add($btnCopy)

$btnClose = New-Object System.Windows.Forms.Button
$btnClose.Text = "Fechar"
$btnClose.Size = New-Object System.Drawing.Size(100, 32)
$btnClose.Location = New-Object System.Drawing.Point(130, 95)
$btnClose.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
$form.Controls.Add($btnClose)

$lblStatus = New-Object System.Windows.Forms.Label
$lblStatus.Text = ""
$lblStatus.AutoSize = $true
$lblStatus.Location = New-Object System.Drawing.Point(250, 102)
$form.Controls.Add($lblStatus)
$script:p2pStatus = $lblStatus

$form.AcceptButton = $btnCopy
$form.CancelButton = $btnClose

$btnCopy.Add_Click({
    try {
        [System.Windows.Forms.Clipboard]::SetText($script:p2pLine)
        $script:p2pStatus.Text = "Copiado para a area de transferencia."
    }
    catch {
        $script:p2pStatus.Text = "Nao foi possivel copiar. Selecione o texto acima."
    }
})

$form.Add_Shown({
    [P2PPopupShow]::ShowWindow($script:p2pForm.Handle, 5) | Out-Null
    [P2PPopupShow]::SetForegroundWindow($script:p2pForm.Handle) | Out-Null
    $script:p2pForm.Activate()
    $script:p2pText.Focus()
    $script:p2pText.SelectAll()
})

[void]$form.ShowDialog()
