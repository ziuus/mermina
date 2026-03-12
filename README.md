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

1. Clone this repository:
   ```bash
   git clone https://github.com/yourusername/mermina.git
   ```

2. Copy configurations to your system:
   ```bash
   # Copy wofi configuration
   cp -r config/wofi ~/.config/
   
   # Copy conky configuration
   cp -r config/conky ~/.config/
   
   # Copy aesthetic configurations
   cp -r aesthetic/conky-clocks ~/.config/
   cp -r aesthetic/wofi-config ~/.config/
   ```

3. Restart your applications or reload configurations as needed.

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