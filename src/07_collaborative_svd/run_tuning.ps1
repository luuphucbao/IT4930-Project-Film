$ErrorActionPreference = 'Stop'
$Py = '.\.venv\Scripts\python.exe'
$Source = 'data\01_bronze\bronze_raw_movielens_ratings.parquet'
$Artifacts = 'src\07_collaborative_svd\artifacts'
$ArtifactsPython = 'src/07_collaborative_svd/artifacts'

if (!(Test-Path $Py)) { throw 'Khong tim thay .venv. Hay chay trong thu muc goc du an.' }
if (!(Test-Path $Source)) { throw "Khong tim thay Bronze source: $Source" }

$configs = @(
    @{ Name = 'lr005_reg002'; LR = '0.005'; Reg = '0.02'; Epochs = '5' },
    @{ Name = 'lr003_reg002'; LR = '0.003'; Reg = '0.02'; Epochs = '5' },
    @{ Name = 'lr005_reg001'; LR = '0.005'; Reg = '0.01'; Epochs = '5' }
)

foreach ($c in $configs) {
    $Model = Join-Path $Artifacts ("tune_{0}.npz" -f $c.Name)
    $Metrics = Join-Path $Artifacts ("tune_{0}.json" -f $c.Name)
    $Validation = Join-Path $Artifacts ("validation_{0}.json" -f $c.Name)
    Write-Host "`n===== CONFIG $($c.Name): train cutoff 80%, validate on 80%-90% =====" -ForegroundColor Cyan
    & $Py -m src.07_collaborative_svd.cli --source $Source --factors 64 --epochs $c.Epochs `
        --learning-rate $c.LR --regularization $c.Reg --test-percent 20 `
        --split-strategy temporal_timestamp --seed 42 --batch-size 250000 `
        --memory-limit 2GB --threads 2 --output $Model --metrics-out $Metrics
    if ($LASTEXITCODE -ne 0) { throw "Training failed for $($c.Name)" }
    & $Py -m src.07_collaborative_svd.validate_window --source $Source --model $Model --output $Validation
    if ($LASTEXITCODE -ne 0) { throw "Validation failed for $($c.Name)" }
}

Write-Host "`n===== Validation summary (lower RMSE is better) =====" -ForegroundColor Green
& $Py -c "import json, pathlib; p=pathlib.Path('$ArtifactsPython'); files=sorted(p.glob('validation_*.json')); rows=[]; [rows.append((f.name, json.loads(f.read_text(encoding='utf-8'))['validation_metrics']['rmse'], json.loads(f.read_text(encoding='utf-8'))['validation_metrics']['mae'], json.loads(f.read_text(encoding='utf-8'))['config']['learning_rate'], json.loads(f.read_text(encoding='utf-8'))['config']['regularization'])) for f in files]; print('FILE | VALIDATION_RMSE | VALIDATION_MAE | LR | REG'); [print(f'{n} | {rmse:.6f} | {mae:.6f} | {lr} | {reg}') for n,rmse,mae,lr,reg in rows]"
