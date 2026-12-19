class Codeback < Formula
  desc "Efficiency tool for connecting to remote servers and opening remote editor windows"
  homepage "https://github.com/xuwd1/codeback"
  url "https://github.com/xuwd1/codeback.git", branch: "master"
  version "0.6"
  license "GPL-3.0-or-later"

  def install
    bin.install "agyback", "connect", "codeback", "cursorback", "devinback", "zedback"
    pkgshare.install "99-codeback.conf"
  end

  def caveats
    <<~EOS
      If this Mac acts as the SSH remote host (Linux connect -> macOS *back),
      enable Remote Login in System Settings and install sshd config:
        sudo mkdir -p /etc/ssh/sshd_config.d
        sudo cp #{pkgshare}/99-codeback.conf /etc/ssh/sshd_config.d/99-codeback.conf
    EOS
  end

  test do
    assert_match "Connect to a remote server", shell_output("#{bin}/connect --help")
    assert_match "Back open antigravity-ide window", shell_output("#{bin}/agyback --help")
    assert_match "Back open vscode window", shell_output("#{bin}/codeback --help")
    assert_match "Back open cursor window", shell_output("#{bin}/cursorback --help")
    assert_match "Back open devin-desktop window", shell_output("#{bin}/devinback --help")
    assert_match "Back open zeditor window", shell_output("#{bin}/zedback --help")
  end
end
