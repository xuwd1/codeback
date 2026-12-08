# Homebrew Installation Guide

Due to modern Homebrew restrictions, `brew install ./codeback.rb` cannot load a formula directly from a file path; formulae must be installed from a Tap.

## Quick Install (from local repository)

Run the helper script to register a local Tap (`local/codeback`), point its formula `url` at your local git repo, and install/reinstall `codeback`:

```zsh
./brew/install.sh
```

Note: `install.sh` installs from committed changes in the current branch. Commit local edits first before re-running `./brew/install.sh`.

## Manual Tap Install

1. Create a local Tap once:
   ```zsh
   brew tap-new --no-git local/codeback
   ```
2. Copy `brew/codeback.rb` into the Tap's `Formula/` directory:
   ```zsh
   cp ./brew/codeback.rb "$(brew --repository)/Library/Taps/local/homebrew-codeback/Formula/codeback.rb"
   ```
   To build from your local checkout instead of GitHub, change the `url` line in the copied `codeback.rb` to:
   ```ruby
   url "file:///path/to/codeback", using: :git, branch: "master"
   ```
3. Install (or reinstall after updates):
   ```zsh
   brew install local/codeback/codeback
   # or after updates:
   brew reinstall local/codeback/codeback
   ```

## Optional: macOS as SSH Remote Host (`Linux connect -> macOS *back`)

Homebrew cannot write directly to `/etc/ssh/sshd_config.d/`. If you connect *to* this Mac from Linux, enable **Remote Login** in System Settings and copy `99-codeback.conf` manually:

```zsh
sudo mkdir -p /etc/ssh/sshd_config.d
sudo cp "$(brew --prefix)/share/codeback/99-codeback.conf" /etc/ssh/sshd_config.d/99-codeback.conf
```

## Uninstall

Run the helper script to uninstall `codeback`, clear its Homebrew cache, and remove the `local/codeback` Tap:

```zsh
./brew/uninstall.sh
```

Or run the commands manually:

```zsh
brew uninstall codeback
brew cleanup -s local/codeback/codeback
brew untap local/codeback
```

Note: If you previously copied `99-codeback.conf` into `/etc/ssh/sshd_config.d/`, remove it manually as well:

```zsh
sudo rm -f /etc/ssh/sshd_config.d/99-codeback.conf
```
