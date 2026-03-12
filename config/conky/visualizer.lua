conky.config = {
    background = true,
    update_interval = 0.1,
    
    own_window = true,
    own_window_type = 'desktop',
    own_window_transparent = true,
    own_window_argb_visual = true,
    own_window_argb_value = 0,
    own_window_hints = 'undecorated,below,sticky,skip_taskbar,skip_pager',
    
    double_buffer = true,
    draw_shades = false,
    draw_outline = false,
    draw_borders = false,
    
    gap_x = 0,
    gap_y = 0,
    minimum_width = 0,
    minimum_height = 0,
    alignment = 'bottom_left',
    
    use_xft = true,
    font = 'JetBrainsMono Nerd Font:size=10',
    xftalpha = 0.8,
    
    default_color = 'FFFFFF',
    color1 = '94e2d5',
    color2 = '89dceb',
    color3 = '74c7ec',
    color4 = '89b4fa',
    color5 = 'cba6f7',
    color6 = 'f5c2e7',
};

conky.text = [[
${execpi 0.1 cava -p /dev/stdin | head -1 | awk '{
    for(i=1;i<=NF;i++) {
        height=$i*20/255;
        printf("${color" (i%6+1) "}▄");
    }
    printf("\n");
}'}
]];
