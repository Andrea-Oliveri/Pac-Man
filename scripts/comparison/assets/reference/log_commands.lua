-- Open log file
local log_path = "snap/command_log.csv"
local log_file = io.open(log_path, "w")
if not log_file then
    error("Could not open " .. log_path .. " for writing")
end
log_file:write("Frame Number,Command,Action\n")

local function log_event(frame_number, field_name, action)
    local line = string.format(
        "%d,%s,%s\n",
        frame_number,
        field_name,
        action
    )

    log_file:write(line)
    -- No flushing because handles by OS and exit handler
end

-- Build tracked inputs
local ports = {}

for _, port in pairs(manager.machine.ioport.ports) do
    local tracked_fields = {}

    for _, field in pairs(port.fields) do
        if not field.is_analog and field.type_class ~= "config" and field.type_class ~= "dipswitch" then

            table.insert(tracked_fields, {
                field = field,
                active = false
            })
        end
    end

    if #tracked_fields > 0 then
        table.insert(ports, {
            port = port,
            fields = tracked_fields
        })
    end
end

-- Frame callback
emu.register_frame(function()
    local frame_number = manager.machine.screens[":screen"]:frame_number()

    for _, port_info in pairs(ports) do
        local port_value = port_info.port:read()

        for _, field_info in pairs(port_info.fields) do
            local field = field_info.field

            local active = (port_value & field.mask) ~= field.defvalue

            if active and not field_info.active then
                log_event(frame_number, field.name, "pressed")
            elseif not active and field_info.active then
                log_event(frame_number, field.name, "released")
            end

            field_info.active = active
        end
    end
end)

-- Ensure flush on exit
emu.register_stop(function()
    if log_file then
        log_file:flush()
        log_file:close()
    end
end)















-- local ports = {}

-- for _, port in pairs(manager.machine.ioport.ports) do
--     local tracked_fields = {}

--     for _, field in pairs(port.fields) do
--         if not field.is_analog and field.type_class ~= "config" and field.type_class ~= "dipswitch" then
--             table.insert(tracked_fields, {
--                 field = field,
--                 active = false
--             })
--         end
--     end

--     if #tracked_fields > 0 then
--         table.insert(ports, {
--             port = port,
--             fields = tracked_fields
--         })
--     end
-- end

-- emu.register_frame(function()
--     local frame_number = manager.machine.screens[":screen"]:frame_number()

--     for _, port_info in pairs(ports) do
--         local port_value = port_info.port:read()

--         for _, field_info in pairs(port_info.fields) do
--             local field = field_info.field

--             local active = (port_value & field.mask) ~= field.defvalue

--             if active and not field_info.active then
--                 print(string.format(
--                     "%d --- %s pressed",
--                     frame_number,
--                     field.name
--                 ))
--             elseif not active and field_info.active then
--                 print(string.format(
--                     "%d --- %s released",
--                     frame_number,
--                     field.name
--                 ))
--             end

--             field_info.active = active
--         end
--     end
-- end)
