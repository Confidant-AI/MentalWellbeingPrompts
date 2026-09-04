#!/bin/bash
# ---------------------------------------------------------------------------
# Copy GGUF weights the grid needs from this box's node-local cache into the
# shared one the L40S nodes mount.
#
# Why this exists: the 3090 box ran with HF_HOME pointing at /local, which is
# node-local storage. gemma-4-31B-it and phi-4 were downloaded there and exist
# nowhere else. A compute node mounting only /data cannot see them, so 279 of
# the 315 judge tasks would either re-download 18GB each or fail outright.
#
# Run this ON THE 3090 BOX (it is the only machine with that /local), not on
# the cluster. rsync -a keeps the HF layout intact: snapshots/ holds relative
# symlinks into blobs/, and dereferencing them would double the space used.
#
#   bash slurm/stage_models.sh            # copy what is missing
#   bash slurm/stage_models.sh --dry-run  # show what would be copied
# ---------------------------------------------------------------------------

set -euo pipefail

SRC=/local/.cache/huggingface/hub
DEST=/data/yazanm/huggingface_cache/hub

# The judges and response models the default grid resolves to. Names are the
# HF cache directory form of the repo ids in MWModelAliases.py.
MODELS=(
    models--unsloth--gemma-4-31B-it-GGUF
    models--unsloth--phi-4-GGUF
)

DRY=()
if [[ "${1:-}" == "--dry-run" ]]; then
    DRY=(--dry-run)
    echo "DRY RUN -- nothing will be written"
fi

mkdir -p "$DEST"

echo "source      $SRC"
echo "destination $DEST"
df -h /data | tail -1
echo

NEEDED=0
for m in "${MODELS[@]}"; do
    if [[ -d "$DEST/$m" ]]; then
        echo "have    $m"
        continue
    fi
    if [[ ! -d "$SRC/$m" ]]; then
        echo "MISSING $m -- not in $SRC either; it will be downloaded at job start" >&2
        continue
    fi
    size=$(du -sh "$SRC/$m" | cut -f1)
    echo "copy    $m ($size)"
    NEEDED=$((NEEDED + 1))
    rsync -a --info=progress2 "${DRY[@]}" "$SRC/$m" "$DEST/"
done

echo
if (( NEEDED == 0 )); then
    echo "shared cache already complete"
else
    echo "staged $NEEDED model(s)"
fi
df -h /data | tail -1
