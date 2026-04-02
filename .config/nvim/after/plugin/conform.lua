require("conform").setup {
  formatters_by_ft = {
    lua = { "stylua" },

    javascript = { "prettier" },
    javascriptreact = { "prettier" }, -- JSX

    typescript = { "prettier" },
    typescriptreact = { "prettier" }, -- TSX

    python = { "black" },
  },
}

vim.keymap.set("n", "<leader>f", function()
  require("conform").format { async = true }
end)
