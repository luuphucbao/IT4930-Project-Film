# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/plot_diagnostics.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Sinh các biểu đồ chẩn đoán mô hình P07 gồm đường cong online training RMSE, phân bố bias người dùng/phim và bản đồ nhiệt nhân tố ẩn.
# ==============================================================================

"""Create P07 training, bias and latent-factor diagnostic plots from saved artifacts."""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np


# Đọc tệp mô hình NPZ và metrics JSON để vẽ, lưu các biểu đồ chẩn đoán RMSE, phân bố bias và ma trận nhân tố ẩn của phim.
def main() -> int:
    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="src/07_collaborative_svd/artifacts/svd_model.npz")
    ap.add_argument("--metrics", default="src/07_collaborative_svd/artifacts/metrics.json")
    ap.add_argument("--out-dir", default="src/07_collaborative_svd/artifacts/plots")
    a = ap.parse_args()
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise SystemExit(r"Thiếu matplotlib. Cài bằng: .\.venv\Scripts\python.exe -m pip install matplotlib") from exc

    model_path = (root/a.model).resolve(); metrics_path = (root/a.metrics).resolve()
    out_dir = (root/a.out_dir).resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    with np.load(model_path, allow_pickle=False) as m:
        metadata = json.loads(str(m["metadata"].item()))
        user_bias = m["user_bias"].astype(np.float32)
        movie_bias = m["movie_bias"].astype(np.float32)
        movie_factors = m["movie_factors"].astype(np.float32)
        movie_ids = m["movie_ids"].astype(np.int64)
        user_factors = m["user_factors"].astype(np.float32)
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))

    epochs = metrics.get("training_summary", {}).get("epochs", [])
    if epochs:
        xs = [int(e["epoch"]) for e in epochs]
        ys = [float(e["train_rmse_online"]) for e in epochs]
        fig, ax = plt.subplots(figsize=(7, 4.5))
        ax.plot(xs, ys, marker="o")
        ax.set(title="P07: online training RMSE by epoch", xlabel="Epoch", ylabel="Online training RMSE")
        ax.grid(True, alpha=0.25); fig.tight_layout()
        path = out_dir / "online_training_rmse.png"; fig.savefig(path, dpi=160); plt.close(fig)
        print(f"Da luu: {path}")
        print("Luu y: day la online training RMSE trong qua trinh cap nhat tham so, khong phai validation RMSE.")

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    axes[0].hist(user_bias, bins=50)
    axes[0].set(title="User bias distribution", xlabel="User bias", ylabel="Number of users")
    axes[1].hist(movie_bias, bins=50)
    axes[1].set(title="Movie bias distribution", xlabel="Movie bias", ylabel="Number of movies")
    fig.tight_layout()
    path = out_dir / "bias_distributions.png"; fig.savefig(path, dpi=160); plt.close(fig)
    print(f"Da luu: {path}")

    # Deterministically spread the sample through sorted movie IDs; display only 16 of 64 factors.
    rows = min(40, len(movie_ids))
    if rows and movie_factors.shape[1]:
        idx = np.unique(np.linspace(0, len(movie_ids)-1, rows, dtype=int))
        factors_to_show = min(16, movie_factors.shape[1])
        fig, ax = plt.subplots(figsize=(10, max(5, len(idx)*0.19)))
        im = ax.imshow(movie_factors[idx, :factors_to_show], aspect="auto", interpolation="nearest")
        ax.set(title="Sample of learned movie latent factors", xlabel="Latent factor", ylabel="Sampled movie (movie_key)")
        ax.set_xticks(range(factors_to_show), [str(i+1) for i in range(factors_to_show)])
        ax.set_yticks(range(len(idx)), [str(int(movie_ids[i])) for i in idx], fontsize=7)
        fig.colorbar(im, ax=ax, label="Factor value")
        fig.tight_layout()
        path = out_dir / "movie_latent_factors_heatmap.png"; fig.savefig(path, dpi=160); plt.close(fig)
        print(f"Da luu: {path}")
    print(f"Config model: {metadata.get('config', {})}")
    print(f"Artifacts plot: {out_dir}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
