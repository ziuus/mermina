# mermina

Minimal terminal-focused configuration repository for Arch Linux with Hyprland.

This repository contains my minimal setup focused on terminal-based workflows and minimal UI configurations.

## Contents

### Wofi Configuration
- Application launcher configuration
- Custom styling and themes
- Keybindings and appearance settings

### Conky Configuration
- System monitoring setup
- Custom clock configurations
- Performance widgets and system information display

## Installation

1. Clone this repository and enter it:
   ```bash
   git clone https://github.com/ziuus/mermina.git
   cd mermina
   ```

2. Preview the copy (Python 3, no sudo), then install if the destination is clear:
   ```bash
   python3 install.py --dry-run
   python3 install.py --apply
   ```

   The default command is preview-only and reports the exact configuration root; `--apply` is required before any write. Paths with symlinked ancestors or parent aliases are refused. The installer validates the reviewed bundle source digests and copies only the tracked Wofi, Conky, and optional aesthetic bundle files into the four directories `wofi`, `conky`, `conky-clocks` and `wofi-config` under `$XDG_CONFIG_HOME` (or `~/.config` if unset). It refuses to replace existing directories, files or symlinks, and does not launch apps, install packages, change keybindings or run scripts. If you have existing Wofi/Conky configurations, leave them in place and review/merge the selected configuration files manually instead.

3. To undo this exact installation from the same checkout and configuration root:
   ```bash
   python3 install.py --rollback
   ```

   The installer records a local `.mermina-install.json` receipt. Rollback verifies the receipt against the reviewed bundle version, fixed paths, digests and modes, then checks the installed file/directory identities. It removes only matching original files and unchanged empty bundle directories, never unrelated files or modified/replaced installed files. If a modified file remains, rollback reports it and retains the receipt. The configuration root itself is kept. Do not edit the receipt or run concurrent configuration changes during copy/rollback.

   Copying the files is not a desktop session setup. Wofi, Conky, Hyprland and the optional script dependencies must already be available if you want to use those features. The optional wallpaper/clock scripts retain their existing HOME-specific paths and should be reviewed before you run them, especially with a custom XDG configuration directory. Native visual behavior and desktop compatibility are not verified by the installer.

## Usage

### Wofi
- Launch with your configured keybinding (typically Super+Space)
- Browse and launch applications
- Custom themes provide minimal, clean appearance

### Conky
- Start conky with your preferred configuration
- Monitor system performance, time, and other metrics
- Multiple clock styles available in the aesthetic directory

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Support

If you have any questions or suggestions, please open an issue on this repository.