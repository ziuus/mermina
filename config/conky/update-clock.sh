#!/bin/bash

COLOR_FILE="$HOME/.config/hypr/colors/dynamic.conf"
CONKY_CONF="$HOME/.config/conky/clock.conf"

# Extract colors from ML4W dynamic colors
if [ -f "$COLOR_FILE" ]; then
    PRIMARY=$(grep -oP 'col.active_border.*?rgba\(\K[A-F0-9]{6}' "$COLOR_FILE" | head -1)
    ACCENT=$(grep -oP 'col.active_border.*?rgba\([A-F0-9]{6}[a-z]{2}\) rgba\(\K[A-F0-9]{6}' "$COLOR_FILE" | head -1)
    SECONDARY=$(grep -oP 'col.inactive_border.*?rgba\(\K[A-F0-9]{6}' "$COLOR_FILE" | head -1)
else
    PRIMARY="FFFFFF"
    ACCENT="60A5FA"
    SECONDARY="A0A0A0"
fi

# Generate conky config with system stats
cat > "$CONKY_CONF" << EOF
conky.config = {
    alignment = 'top_right',
    background = false,
    double_buffer = true,
    font = 'Inter:size=10',
    gap_x = 80,
    gap_y = 80,
    minimum_width = 400,
    no_buffers = true,
    out_to_wayland = true,
    own_window = true,
    own_window_class = 'conky-clock',
    own_window_type = 'desktop',
    own_window_transparent = true,
    own_window_argb_visual = true,
    own_window_argb_value = 0,
    own_window_hints = 'undecorated,below,sticky,skip_taskbar,skip_pager',
    update_interval = 1.0,
    use_xft = true,
    
    color1 = '${PRIMARY}',
    color2 = '${SECONDARY}',
    color3 = '${ACCENT}',
}

conky.text = [[
\${alignc}\${color1}\${font Inter:weight=200:size=110}\${time %H:%M}\${font}
\${voffset 20}\${alignc}\${color2}\${font Inter:size=20}\${time %A}\${font}
\${voffset 5}\${alignc}\${color3}\${font Inter:weight=600:size=16}\${time %B %d, %Y}\${font}

\${voffset 30}\${alignc}\${color2}\${font Inter:size=14}CPU \${color3}\${cpu}%  \${color2}RAM \${color3}\${memperc}%\${font}
\${voffset 5}\${alignc}\${color3}\${cpubar 8,200}\${font}
\${voffset 5}\${alignc}\${color3}\${membar 8,200}\${font}
\${voffset 10}\${alignc}\${color2}\${font Inter:size=14}Battery \${color3}\${battery_percent}%\${font}
\${voffset 5}\${alignc}\${color3}\${battery_bar 8,200}\${font}
]]
EOF

killall conky 2>/dev/null
sleep 0.2
conky -c "$CONKY_CONF" &
