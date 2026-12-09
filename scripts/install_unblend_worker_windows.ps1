$ErrorActionPreference = 'Stop'

# Isolated PyTorch stack: do not alter the main Studio environment.
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$WorkerRoot = Join-Path $ProjectRoot '.unblend-worker'
$PythonExe = Join-Path $WorkerRoot 'Scripts\python.exe'

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw 'Python Launcher (py.exe) not found. Install Python 3.12 x64 first.'
}
if (-not (Test-Path $PythonExe)) {
    Write-Host 'Creating isolated Python 3.12 environment for Unblend...'
    py -3.12 -m venv $WorkerRoot
}
if (-not (Test-Path $PythonExe)) { throw 'Could not create the Unblend worker environment.' }

Write-Host 'Installing PyTorch 2.13.0 + CUDA 12.6 and TorchAudio 2.11.0...'
& $PythonExe -m pip install --upgrade pip
& $PythonExe -m pip install --extra-index-url https://download.pytorch.org/whl/cu126 torch==2.13.0+cu126 torchaudio==2.11.0+cu126

Write-Host 'Installing Unblend 1.0.2...'
& $PythonExe -m pip install unblend==1.0.2 imageio-ffmpeg

Write-Host 'Installing Audio Separator 0.49.1 for lead-vocal extraction and de-reverb...'
& $PythonExe -m pip install audio-separator==0.49.1

$Check = @'
import torch
import torchaudio
import unblend
import audio_separator
import numpy
print('PyTorch:', torch.__version__)
print('TorchAudio:', torchaudio.__version__)
print('Unblend:', unblend.__version__)
print('Audio Separator:', audio_separator.__version__ if hasattr(audio_separator, '__version__') else 'installed')
print('NumPy:', numpy.__version__)
print('CUDA available:', torch.cuda.is_available())
for index in range(torch.cuda.device_count()):
    print('GPU', index, torch.cuda.get_device_name(index), torch.cuda.get_device_capability(index))
if not torch.cuda.is_available():
    raise SystemExit('CUDA is unavailable. Check the NVIDIA driver and CUDA 12.6 wheel compatibility.')
'@
& $PythonExe -c $Check

Write-Host ''
Write-Host 'Unblend worker installed separately at:'
Write-Host $WorkerRoot
Write-Host 'Use this worker Python to run scripts/smoke_separate_vocals_unblend.py with --device cuda.'
