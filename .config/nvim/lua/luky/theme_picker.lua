local M = {}

local theme_file = vim.fn.stdpath("config") .. "/lua/luky/current_theme.lua"

local function save_theme(theme)
  local f = io.open(theme_file, "w")
  if f then
    f:write(string.format('return "%s"\n', theme))
    f:close()
  end
end

function M.apply(theme)
  local ok, err = pcall(vim.cmd, "colorscheme " .. theme)
  if ok then
    save_theme(theme)
    vim.notify("Theme đổi thành: " .. theme, vim.log.levels.INFO)
  else
    vim.notify("Không load được theme " .. theme .. ": " .. tostring(err), vim.log.levels.ERROR)
  end
end

function M.load_saved()
  local ok, theme = pcall(dofile, theme_file)
  if ok and theme then
    pcall(vim.cmd, "colorscheme " .. theme)
  end
end

function M.pick()
  local builtin = require("telescope.builtin")
  builtin.colorscheme({
    enable_preview = true,
    attach_mappings = function(prompt_bufnr)
      local actions = require("telescope.actions")
      local action_state = require("telescope.actions.state")

      actions.select_default:replace(function()
        local entry = action_state.get_selected_entry()
        actions.close(prompt_bufnr)

        local theme = entry.value or entry.text or entry[1]
        M.apply(theme)
      end)

      return true
    end,
  })
end

return M
