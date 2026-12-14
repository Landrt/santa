import csv, json, os, shutil, subprocess, tarfile, time, zipfile

SHARD_ID = int(os.environ.get("SHARD_ID", "0"))
NUM_SHARDS = int(os.environ.get("NUM_SHARDS", "8"))
PANEL = os.environ.get("PANEL", "50B")
MODE = os.environ.get("MODE", "spine-chokudai")
SECS = os.environ.get("SECS_PER_PUZZLE", "30.0")
RESTARTS = os.environ.get("FRESH_RESTARTS", "4")

WORK = os.path.abspath("work_v5")
COMP_DIR = os.path.join(WORK, "comp")
DS_DIR = os.path.join(WORK, "ds")
OUT_DIR = os.path.abspath("shard_out")
os.makedirs(COMP_DIR, exist_ok=True)
os.makedirs(DS_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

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
PANELS_SRC = os.path.join(WORK, "panels.json")
SOLVER = os.path.join(WORK, "elf_solver")
REFEREE = os.path.join(WORK, "elf_referee")

for fn in ["elf_solver", "elf_referee", "elf_vault", "panels.json", "best_submission.csv", "referee_py.py"]:
    src = os.path.join(DS_DIR, fn)
    if os.path.exists(src):
        shutil.copy2(src, os.path.join(WORK, fn))
for b in [SOLVER, REFEREE, os.path.join(WORK, "elf_vault")]:
    if os.path.exists(b):
        os.chmod(b, 0o755)

chk = subprocess.run([REFEREE, "validate", PUZZLES, VAULT], text=True, capture_output=True)
if chk.returncode != 0:
    print("Compiling Pure-Rust v5 from solver_rust_src.tar.gz...", flush=True)
    src_dir = os.path.join(WORK, "rust_src")
    os.makedirs(src_dir, exist_ok=True)
    with tarfile.open(os.path.join(DS_DIR, "solver_rust_src.tar.gz"), "r:gz") as tf:
        tf.extractall(src_dir)
    cargo_root = src_dir if os.path.exists(os.path.join(src_dir, "Cargo.toml")) else os.path.join(src_dir, "solver_rust")
    subprocess.run(["cargo", "build", "--release"], cwd=cargo_root, check=True)
    for bname in ["elf_solver", "elf_referee", "elf_vault"]:
        shutil.copy2(os.path.join(cargo_root, "target", "release", bname), os.path.join(WORK, bname))
        os.chmod(os.path.join(WORK, bname), 0o755)
    chk = subprocess.run([REFEREE, "validate", PUZZLES, VAULT], text=True, capture_output=True, check=True)

print(f"=== Shard {SHARD_ID}/{NUM_SHARDS} | CPUs={os.cpu_count()} | {chk.stdout.strip()} ===", flush=True)

with open(PANELS_SRC) as f:
    panels = json.load(f)

if PANEL in panels and isinstance(panels[PANEL], list):
    all_ids = panels[PANEL]
else:
    all_ids = []
    with open(PUZZLES, newline="") as f:
        for r in csv.DictReader(f):
            bl = int(r["value_limit"]).bit_length()
            if PANEL == "60B" and bl >= 60:
                all_ids.append(r["id"])
            elif PANEL == "50B" and 50 <= bl < 60:
                all_ids.append(r["id"])
            elif PANEL == "40B" and 40 <= bl < 50:
                all_ids.append(r["id"])
            elif PANEL == "ALL":
                all_ids.append(r["id"])

assert all_ids, f"Aucun puzzle trouvé pour le panel {PANEL}"
my_ids = [pid for idx, pid in enumerate(all_ids) if idx % NUM_SHARDS == SHARD_ID]
panels["P20"] = my_ids
SHARD_PANELS = os.path.join(WORK, "panels_shard.json")
with open(SHARD_PANELS, "w") as f:
    json.dump(panels, f)

print(f"Panel {PANEL}: {len(my_ids)}/{len(all_ids)} puzzles assignés au shard {SHARD_ID}.", flush=True)
cand_path = os.path.join(OUT_DIR, f"cand_shard_{SHARD_ID}.csv")

env = os.environ.copy()
env["RAYON_NUM_THREADS"] = str(os.cpu_count() or 4)

t0 = time.time()
if MODE == "fresh-synth":
    cmd = [SOLVER, "fresh-synth", PUZZLES, VAULT, SHARD_PANELS, "P20", RESTARTS, SECS, cand_path]
elif MODE == "spine-chokudai":
    cmd = [SOLVER, "spine-chokudai", PUZZLES, VAULT, SHARD_PANELS, "P20", RESTARTS, SECS, cand_path]
elif MODE == "ejection-tabu":
    cmd = [SOLVER, "ejection-tabu", PUZZLES, VAULT, SHARD_PANELS, "P20", SECS, cand_path]
else:
    cmd = [SOLVER, "triwalk-gof", PUZZLES, VAULT, SHARD_PANELS, "P20", SECS, cand_path]

print("Running:", " ".join(cmd), flush=True)
subprocess.run(cmd, env=env, check=False)

if os.path.exists(cand_path) and os.path.getsize(cand_path) > 20:
    print(f"Shard {SHARD_ID} terminé en {(time.time()-t0)/60:.1f}m | candidat={os.path.getsize(cand_path)} bytes", flush=True)
else:
    with open(cand_path, "w") as f:
        f.write("")
    print(f"Shard {SHARD_ID} terminé en {(time.time()-t0)/60:.1f}m | aucune amélioration locale.", flush=True)
