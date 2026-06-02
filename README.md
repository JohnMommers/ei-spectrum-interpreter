# EI Mass Spectrum Interpreter

A browser-based interface for interpreting unknown 70 eV GC-EI mass spectra with SpecTUS.

## What it does

- Accepts pasted `m/z intensity` peak lists.
- Normalizes and plots the mass spectrum.
- Sends the spectrum to a real trained SpecTUS inference service through a local Python proxy.
- Displays ranked candidate SMILES with confidence scores.
- Draws 2D molecular structures for candidate molecules.

## Run locally

Start the local proxy:

```powershell
.\start_spectus_proxy.ps1
```

Then open:

```text
http://127.0.0.1:8787/
```

## Model backend

The app calls the public SpecTUS demo API described in:

- https://github.com/ljocha/spectus-demo
- https://huggingface.co/MS-ML/SpecTUS_pretrained_only
- https://arxiv.org/abs/2502.05114

The model is not bundled in the browser. The local proxy forwards spectra to the trained SpecTUS service and returns candidate structures.
