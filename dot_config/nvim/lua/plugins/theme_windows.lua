-- Windows stand-in for theme.lua, which is a symlink elsewhere and would need
-- Developer Mode here. lazy.nvim cannot watch a theme change through this file,
-- so restart Neovim after `theme set`.
return require("themes.gruvbox")
