<# Rebuilds everything in ..\Content\Animals: models, animations, textures, sounds, definitions.
   .\build.ps1                 all of it (about a minute)
   .\build.ps1 Bovahex         one animal, then the shared files
   Preview sheets go to %TEMP%\animals-of-verdure. Needs Blender 5 and the .NET 9 SDK. #>
param([string[]]$Animals = @('Lupraxi', 'Tigrathul', 'Bovahex', 'Gazelith', 'Simiwisp', 'Glacilop'), [string]$Blender = "$env:ProgramFiles\Blender Foundation\Blender 5.2\blender.exe")
$ErrorActionPreference = 'Stop'; Set-Location $PSScriptRoot
$game = ([xml](Get-Content ..\Game2Dir.local.props)).Project.PropertyGroup.Game2Dir
$preview = Join-Path $env:TEMP 'animals-of-verdure'; New-Item -ItemType Directory -Force $preview, build, ..\Content\Animals\Sounds | Out-Null
$python = (Get-ChildItem (Split-Path $Blender) -Filter python.exe -Recurse | Select-Object -First 1).FullName
$jobs = foreach ($a in $Animals) { Start-Process $Blender "-b --factory-startup -t 3 --python-exit-code 1 --python animals.py -- $a build `"$preview`"" -PassThru -NoNewWindow -RedirectStandardOutput "$preview\$a.log" -RedirectStandardError "$preview\$a.err" }
$jobs | ForEach-Object { $null = $_.Handle; $_.WaitForExit(); if ($_.ExitCode) { throw "An animal failed to build: see $preview\*.log" } }
& $Blender -b --factory-startup --python-exit-code 1 --python content.py; if ($LASTEXITCODE) { throw 'content.py failed' }
& $python sounds.py ..\Content\Animals\Sounds; if ($LASTEXITCODE) { throw 'sounds.py failed' }
dotnet build VrmBuilder -v q -nologo; if ($LASTEXITCODE) { throw 'VrmBuilder does not compile' }
$i = 0
foreach ($n in 'Lupraxi', 'Tigrathul', 'Bovahex', 'Gazelith', 'Simiwisp', 'Glacilop', 'Blood') { $i++
    dotnet "$env:TEMP\se2-animals-vrmbuilder\bin\net9.0\VrmBuilder.dll" $game build "build\$n.mesh" "..\Content\Animals\$n.vrm" ('a7c41e90-3b52-4d68-9f0e-2c85d6b1{0:d2}01' -f $i); if ($LASTEXITCODE) { throw "$n.vrm failed" } }
