-- Extra autostart processes.
-- o.launch_on_start("my-service")

-- Draw X11 apps such as Steam at 1.5x. Omarchy leaves XWayland unscaled, and
-- Steam ignores STEAM_FORCE_DESKTOPUI_SCALING but follows Xft.dpi.
-- Xft.dpi values: 96 = 1x, 120 = 1.25x, 144 = 1.5x, 192 = 2x.
o.exec_on_start([[xprop -root -f RESOURCE_MANAGER 8s -set RESOURCE_MANAGER "$(printf 'Xft.dpi:\t144\n')"]])
