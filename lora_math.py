def fmt(n):
    return f"{n/1e9:.2f} B" if n >= 1e9 else f"{n/1e6:.2f} M" if n >= 1e6 else f"{n:,}"

# 1. One weight table inside a model
d = 4096
for r in [4, 8, 16, 64]:
    full = d * d
    lora = d * r + r * d
    print(f"rank {r:3}: full {fmt(full):>9}  vs  LoRA {fmt(lora):>9}  →  {100 * lora / full:.2f}%")

# 2. A whole 7B model (rough memory estimates)
params = 7e9
print("\nRough GPU memory to fine-tune a 7B model:")
print(f"  Full fine-tuning (~16 bytes/param)  : {params * 16 / 1e9:6.0f} GB")
print(f"  LoRA  (16-bit frozen base + small)  : {params * 2 / 1e9 + 2:6.0f} GB")
print(f"  QLoRA (4-bit frozen base + small)   : {params * 0.5 / 1e9 + 2:6.0f} GB")

# 3. Storing 50 customer-specific variants
full_copy_gb = params * 2 / 1e9          # one full 16-bit model
adapter_mb = 30                           # a typical LoRA adapter size
print(f"\n50 variants as full copies : {50 * full_copy_gb:,.0f} GB")
print(f"50 variants as LoRA adapters: {50 * adapter_mb / 1000:.1f} GB  (+ one {full_copy_gb:.0f} GB base)")