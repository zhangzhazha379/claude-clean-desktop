param([switch]$Staged)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$fx = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
Add-Type -AssemblyName System.Drawing
$bmp = New-Object Drawing.Bitmap 128,128
$g = [Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
function Draw-Tile($x,$y,$size,$r,$color) {
    $p = New-Object Drawing.Drawing2D.GraphicsPath
    $p.AddArc($x,$y,$r,$r,180,90)
    $p.AddArc(($x+$size-$r),$y,$r,$r,270,90)
    $p.AddArc(($x+$size-$r),($y+$size-$r),$r,$r,0,90)
    $p.AddArc($x,($y+$size-$r),$r,$r,90,90)
    $p.CloseFigure()
    $brush = New-Object Drawing.SolidBrush ([Drawing.ColorTranslator]::FromHtml($color))
    $g.FillPath($brush,$p)
    $p.Dispose()
    $brush.Dispose()
}
Draw-Tile 4 4 120 56 '#172844'
Draw-Tile 25 25 35 15 '#80ACFF'
Draw-Tile 68 25 35 15 '#50DEC5'
Draw-Tile 25 68 35 15 '#F6FAFF'
Draw-Tile 68 68 35 15 '#8896FF'
$g.Dispose()
$ico = Join-Path $root 'src\app.ico'
$buf = New-Object IO.MemoryStream
$bmp.Save($buf,[Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
$bw = New-Object IO.BinaryWriter ([IO.File]::Create($ico))
$bw.Write([byte[]]@(0,0,1,0,1,0,128,128,0,0,1,0,32,0))
$bw.Write([int]$buf.Length)
$bw.Write([int]22)
$bw.Write($buf.ToArray())
$bw.Close()
$buf.Dispose()
$refs = @('System.dll','System.Core.dll','System.Xaml.dll','System.Drawing.dll','System.Windows.Forms.dll','System.Web.Extensions.dll','WPF\WindowsBase.dll','WPF\PresentationFramework.dll','WPF\PresentationCore.dll') | ForEach-Object { '/r:' + (Join-Path $fx $_) }
$sources = Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.cs' | Select-Object -ExpandProperty FullName
$target = if($Staged) { 'ClaudeManager.next.exe' } else { 'ClaudeManager.exe' }
& "$fx\csc.exe" /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 "/win32icon:$ico" "/out:$root\$target" $refs $sources
if ($LASTEXITCODE -ne 0) {throw 'Build failed.'}
