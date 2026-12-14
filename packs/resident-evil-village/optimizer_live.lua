-- optimizer_live.lua - PCVR Performance Optimizer's reader for Resident Evil Village (REFramework).
-- Put in reframework/autorun by the Optimizer for a tour and taken out again when the tour ends.
--
-- Every READ_EVERY seconds it writes reframework/data/optimizer/live.json:
--   render   every value the running game is really using for its graphics (via.render.RenderConfig's getters),
--            enum values by name ("HIGHEST"), the rest as they are (true, 1.0)
--   choices  once: each enum setting's possible names, in the engine's order
--   in_play  true while there is a player in the world (false on the title screen and in the main menu)
--   t, n     the game's own clock and a counter, so the app can tell the file is fresh
-- It only reads. It never changes a setting and never touches a save. (Tefa 2026-12-14: the file can say one thing
-- while the game shows another; the VR mod forces some settings off while the game runs. This is how the Optimizer
-- tells which of its changes the game really took.)

local READ_EVERY = 2.0
local OUT = "optimizer/live.json"

local renderer = sdk.get_native_singleton("via.render.Renderer")
local renderer_td = sdk.find_type_definition("via.render.Renderer")
local rc_td = sdk.find_type_definition("via.render.RenderConfig")

local getters = nil       -- { {name=, method=, enum=td or nil} }
local choices = nil       -- name -> { "LOWEST", ... }
local enum_names = {}     -- enum type full name -> { [value] = name }
local last, n = -100.0, 0

local function enum_table(td)
    local full = td:get_full_name()
    if enum_names[full] then return enum_names[full] end
    local byval, list = {}, {}
    for _, f in ipairs(td:get_fields()) do
        if f:is_static() then
            local ok, v = pcall(function() return f:get_data(nil) end)
            if ok and v ~= nil then
                byval[tonumber(v)] = f:get_name()
                table.insert(list, { v = tonumber(v), name = f:get_name() })
            end
        end
    end
    table.sort(list, function(a, b) return a.v < b.v end)
    local names = {}
    for _, e in ipairs(list) do table.insert(names, e.name) end
    enum_names[full] = { byval = byval, names = names }
    return enum_names[full]
end

local function is_enum(td)
    local p = td and td:get_parent_type()
    return p ~= nil and p:get_full_name() == "System.Enum"
end

local function build_getters()
    getters, choices = {}, {}
    if rc_td == nil then return end
    for _, m in ipairs(rc_td:get_methods()) do
        local name = m:get_name()
        if name:sub(1, 4) == "get_" and m:get_num_params() == 0 and not m:is_static() then
            local rt = m:get_return_type()
            local g = { name = name:sub(5), method = m, enum = nil }
            if rt ~= nil and is_enum(rt) then
                g.enum = enum_table(rt)
                choices[g.name] = g.enum.names
            end
            table.insert(getters, g)
        end
    end
end

-- Menu screens: a player exists behind Village's main menu too (seen 2026-12-14: the main menu's dialog over the
-- swamp read as "in play"), so in play also needs no menu screen drawn in the last MENU_HOLD seconds. Names from
-- re8_vr.lua's menu list; every screen drawn lately is written as "gui" so new ones can be learned.
local MENU_HOLD = 1.0
local MENUS = { GUIMainMenu = true, GUIPause = true, GUISaveLoad = true, GUIInventory = true, GUIInventoryMenu = true,
                GUIMap = true, GUIBonusMenu = true, GUIPhotoMode = true, GUITitle = true, GUITitleMenu = true,
                GUIOption = true, GUIOptionMenu = true, GUILoading = true, GUINowLoading = true }
local last_menu, seen_gui = -100.0, {}

re.on_pre_gui_draw_element(function(element, context)
    local ok, name = pcall(function() return element:call("get_GameObject"):call("get_Name") end)
    if ok and name then
        local now = os.clock()
        seen_gui[name] = now
        if MENUS[name] or name:find("Title") or name:find("Load") or name:find("MainMenu") then last_menu = now end
    end
    return true
end)

local function in_play()
    local ok, p = pcall(function() return re8vr ~= nil and re8vr.player ~= nil end)
    return (ok and p or false) and os.clock() - last_menu > MENU_HOLD
end

local function gui_now()
    local out, now = {}, os.clock()
    for name, t in pairs(seen_gui) do
        if now - t < 3.0 then table.insert(out, name) else seen_gui[name] = nil end
    end
    table.sort(out)
    return out
end

re.on_frame(function()
    local now = os.clock()
    if now - last < READ_EVERY then return end
    last = now
    if renderer == nil or renderer_td == nil then return end
    local ok_rc, rc = pcall(sdk.call_native_func, renderer, renderer_td, "get_RenderConfig")
    if not ok_rc or rc == nil then return end
    if getters == nil then build_getters() end
    local render = {}
    for _, g in ipairs(getters) do
        local ok, v = pcall(function() return g.method:call(rc) end)
        if ok and v ~= nil then
            local tv = type(v)
            if g.enum ~= nil then
                local num = tonumber(v)
                render[g.name] = (num and g.enum.byval[num]) or tostring(v)
            elseif tv == "boolean" or tv == "number" or tv == "string" then
                render[g.name] = v
            end
        end
    end
    n = n + 1
    local out = { t = now, n = n, in_play = in_play(), gui = gui_now(), render = render, choices = choices }
    json.dump_file(OUT, out)
end)
