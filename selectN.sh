python3 - << 'EOF'
import numpy as np

vals = [int(x.strip()) for x in open("reynolds_100_samples.txt") if x.strip()]
vals = [int(x.strip()) for x in open("reynolds_1500_2500_samples.txt") if x.strip()]
n = 130

idx = np.linspace(0, len(vals)-1, n).round().astype(int)
subset = [vals[i] for i in idx]

with open("reynolds_N_samples.txt","w") as f:
    for v in subset:
        f.write(f"{v}\n")

print("Selected Reynolds numbers:")
print(subset)
EOF
