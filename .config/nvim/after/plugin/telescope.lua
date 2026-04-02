

require("telescope").setup({
  defaults = {
    file_previewer = require("telescope.previewers").vim_buffer_cat.new,
    grep_previewer = require("telescope.previewers").vim_buffer_vimgrep.new,
    qflist_previewer = require("telescope.previewers").vim_buffer_qflist.new,
    preview = {
      treesitter = false,
    },
  },
  pickers = {
    colorscheme = {
      enable_preview = false,
      previewer = false,
      theme = "dropdown",
    },
  },
})

local telescope = require('telescope.builtin')
vim.keymap.set('n', '<leader>ff', telescope.find_files, { desc = 'Tìm file' })
vim.keymap.set('n', '<leader>fg', telescope.live_grep, { desc = 'Grep chuỗi' })
vim.keymap.set('n', '<leader>fb', telescope.buffers, { desc = 'Tìm buffer' })
vim.keymap.set('n', '<leader>fh', telescope.help_tags, { desc = 'Tìm help' })
vim.keymap.set('n', '<leader>fs', telescope.lsp_document_symbols, { desc = 'Tìm symbol' })
