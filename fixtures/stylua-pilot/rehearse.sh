set -euo pipefail
s=$PILOT_WORK
rel=.config/nvim/.stylua.toml
target=$HOME/$rel
source=$s/config/migration/stylua.toml
legacy=$s/legacy
cm() { "$CHEZMOI" --config "$s/chezmoi.toml" --source "$legacy" --destination "$HOME" --cache "$s/xdg/cache" --persistent-state "$s/xdg/state.boltdb" "$@"; }
hm() { local mode=$1 action=$2 old=${3-}; bash -ec 'newGenPath=$1; if [[ -n $2 ]]; then oldGenPath=$2; fi; source "$3"' _ "$s/$mode-gen" "$old" "$s/$mode-$action.sh"; }
metadata() { /usr/bin/stat -f '%p:%u:%g' "$1"; }
mkdir -p "$legacy/dot_config/nvim" "$HOME/.config/nvim" "$s/on-gen" "$s/off-gen" "$s/store/a-home-manager-files/.config/nvim" "$s/store/b-home-manager-files"
: > "$s/chezmoi.toml"
cp "$source" "$legacy/dot_config/nvim/dot_stylua.toml"
cp "$source" "$s/store/a-home-manager-files/$rel"
ln -s "$s/store/a-home-manager-files" "$s/on-gen/home-files"
ln -s "$s/store/b-home-manager-files" "$s/off-gen/home-files"
printf 'neighbor\n' > "$HOME/.config/nvim/neighbor"
neighbor_meta=$(metadata "$HOME/.config/nvim/neighbor")
cm managed --path-style=absolute | grep -Fxq "$target"
cm apply "$target"
[[ -f $target && ! -L $target ]]; cmp -s "$source" "$target"; original_meta=$(metadata "$target")
printf 'different isolated bytes\n' > "$target"
rc=0; hm on check || rc=$?
[[ $rc == 1 && ! -L $target && $(cat "$target") == 'different isolated bytes' ]]
cp "$source" "$target"
hm on check; hm on link
[[ -f $target && ! -L $target ]]; cmp -s "$source" "$target"
printf '%s\n' "$rel" > "$legacy/.chezmoiignore"
if cm managed --path-style=absolute | grep -Fxq "$target"; then exit 1; fi
rm "$target"
hm on check; hm on link
[[ -L $target && $(readlink "$target") == "$s/store/a-home-manager-files/$rel" ]]; cmp -s "$source" "$target"
hm on check; hm on link "$s/on-gen"
[[ -L $target && $(readlink "$target") == "$s/store/a-home-manager-files/$rel" ]]; cmp -s "$source" "$target"
hm off check; hm off link "$s/on-gen"
[[ ! -e $target && ! -L $target ]]
rm "$legacy/.chezmoiignore"
cm managed --path-style=absolute | grep -Fxq "$target"
cm apply --force "$target"
[[ -f $target && ! -L $target && $(metadata "$target") == "$original_meta" ]]; cmp -s "$source" "$target"
hm off check; hm off link "$s/on-gen"
[[ -f $target && ! -L $target && $(metadata "$target") == "$original_meta" ]]; cmp -s "$source" "$target"
[[ $(cat "$HOME/.config/nvim/neighbor") == neighbor && $(metadata "$HOME/.config/nvim/neighbor") == "$neighbor_meta" ]]
