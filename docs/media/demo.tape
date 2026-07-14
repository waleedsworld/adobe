# Stock Studio demo — render with:  vhs docs/media/demo.tape
# (adjust the venv/repo paths below to your checkout)
Output "demo.gif"
Set Shell "zsh"
Set FontSize 18
Set Width 1200
Set Height 720
Set Padding 22
Set Theme "Catppuccin Mocha"
Set TypingSpeed 32ms
Hide
Type "setopt interactive_comments; source venv/bin/activate && clear"
Enter
Sleep 400ms
Show
Type "stock-studio doctor"
Enter
Sleep 2600ms
Type "clear"
Enter
Type "stock-studio prompt 'water splash' --variant a"
Enter
Sleep 1600ms
Type "stock-studio prompt 'water splash' --variant b"
Enter
Sleep 1900ms
Type "clear"
Enter
Type "stock-studio metadata --show 'architecture'"
Enter
Sleep 2600ms
Sleep 1000ms
