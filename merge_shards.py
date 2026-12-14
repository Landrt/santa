import glob, os, re, shutil, subprocess, tarfile, zipfile

BASELINE_SCORE = 124467
MIN_GAIN_TO_SUBMIT = 100
AUTO_SUBMIT = os.environ.get("AUTO_SUBMIT", "true").lower() == "true"

WORK = os.path.abspath("work_merge")
COMP_DIR = os.path.join(WORK, "comp")
DS_DIR = os.path.join(WORK, "ds")
os.makedirs(COMP_DIR, exist_ok=True)
os.makedirs(DS_DIR, exist_ok=True)

token = os.environ.get("KAGGLE_API_TOKEN", "").strip()
assert token, "Secret KAGGLE_API_TOKEN manquant !"
os.makedirs(os.path.expanduser("~/.kaggle"), exist_ok=True)
with open(os.path.expanduser("~/.kaggle/access_token"), "w") as f:
    f.write(token + "\n")
os.chmod(os.path.expanduser("~/.kaggle/access_token"), 0o600)

subprocess.run(["kaggle", "competitions", "download", "-c", "santa-2026", "-f", "puzzles.csv", "-p", COMP_DIR, "--force"], check=True)
pz_zip = os.path.join(COMP_DIR, "puzzles.csv.zip")
if os.path.exists(pz_zip):
    with zipfile.ZipFile(pz_zip) as zf:
        zf.extractall(COMP_DIR)

subprocess.run(["kaggle", "datasets", "download", "-d", "landryyoucheu/santa-2026-elf-solver-rust", "-p", DS_DIR, "--unzip", "--force"], check=True)

PUZZLES = os.path.join(COMP_DIR, "puzzles.csv")
VAULT = os.path.join(WORK, "best_submission.csv")
OUT_SUB = os.path.abspath("merged_submission.csv")
REFEREE = os.path.join(WORK, "elf_referee")
VAULT_BIN = os.path.join(WORK, "elf_vault")
REF_PY = os.path.join(WORK, "referee_py.py")

for fn in ["elf_referee", "elf_vault", "best_submission.csv", "referee_py.py"]:
    shutil.copy2(os.path.join(DS_DIR, fn), os.path.join(WORK, fn))
for b in [REFEREE, VAULT_BIN]:
    os.chmod(b, 0o755)

chk = subprocess.run([REFEREE, "validate", PUZZLES, VAULT], text=True, capture_output=True)
if chk.returncode != 0:
    src_dir = os.path.join(WORK, "rust_src")
    os.makedirs(src_dir, exist_ok=True)
    with tarfile.open(os.path.join(DS_DIR, "solver_rust_src.tar.gz"), "r:gz") as tf:
        tf.extractall(src_dir)
    cargo_root = src_dir if os.path.exists(os.path.join(src_dir, "Cargo.toml")) else os.path.join(src_dir, "solver_rust")
    subprocess.run(["cargo", "build", "--release", "--bin", "elf_referee", "--bin", "elf_vault"], cwd=cargo_root, check=True)
    for bname in ["elf_referee", "elf_vault"]:
        shutil.copy2(os.path.join(cargo_root, "target", "release", bname), os.path.join(WORK, bname))
        os.chmod(os.path.join(WORK, bname), 0o755)

cands = [p for p in sorted(glob.glob("all_shards/**/cand_shard_*.csv", recursive=True)) if os.path.getsize(p) > 20]
print(f"Candidats non-vides trouvés : {len(cands)}", flush=True)
shutil.copy2(VAULT, OUT_SUB)
if cands:
    subprocess.run([VAULT_BIN, PUZZLES, OUT_SUB, OUT_SUB] + cands, check=True)

v_rust = subprocess.run([REFEREE, "validate", PUZZLES, OUT_SUB], text=True, capture_output=True, check=True)
print("RUST REFEREE:", v_rust.stdout.strip(), flush=True)
v_py = subprocess.run(["python3", REF_PY, PUZZLES, OUT_SUB], text=True, capture_output=True, check=True)
print("PY REFEREE:  ", v_py.stdout.strip(), flush=True)

m = re.search(r"\btotal=(\d+)\b", v_rust.stdout)
assert m, f"Score introuvable dans {v_rust.stdout}"
new_score = int(m.group(1))
gain = BASELINE_SCORE - new_score
print(f"=== MERGE FINAL: {new_score} (gain = {gain} vs baseline {BASELINE_SCORE}) ===", flush=True)

if AUTO_SUBMIT and gain >= MIN_GAIN_TO_SUBMIT:
    print(f"Gain >= {MIN_GAIN_TO_SUBMIT} atteint ! Soumission automatique sur Kaggle...", flush=True)
    subprocess.run([
        "kaggle", "competitions", "submit", "-c", "santa-2026",
        "-f", OUT_SUB, "-m", f"GitHub Fleet Pure-Rust v4 {new_score} (-{gain})"
    ], check=True)
else:
    print(f"Pas de soumission Kaggle (gain={gain} < seuil {MIN_GAIN_TO_SUBMIT}).", flush=True)
