# Record with: vhs assets/demo.tape   (run from the repo root; writes only to a temp dir)
Output assets/demo.gif

Set Shell "zsh"
Set FontSize 15
Set Width 1100
Set Height 400
Set Padding 20
Set Theme "Catppuccin Mocha"
Set TypingSpeed 35ms

Hide
Type 'R=$PWD; D=$(mktemp -d); ln -s "$R" "$D/precept"; mkdir "$D/my-repo"; cd "$D/my-repo"; PS1="my-repo $ "'
Enter
Sleep 200ms
Type "clear"
Enter
Sleep 300ms
Show

Type '../precept/setup.sh --project | grep -E "skills:|Done"'
Enter
Sleep 2.5s

Type "wc -c AGENTS.md"
Enter
Sleep 1.2s

Type "ls .agents/skills | head -6"
Enter
Sleep 2s

Type "ls .agents/skills | wc -l"
Enter
Sleep 2.5s
