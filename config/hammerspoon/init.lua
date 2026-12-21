-- Open or switch to Orca after two quick taps of the right Command key.
local ORCA_BUNDLE_ID = "com.stablyai.orca"
local rightCommand = hs.keycodes.map.rightcmd
local events = hs.eventtap.event.types
local tapInterval = 0.35
local commandDownAt, lastTapAt

orcaDoubleCommand = hs.eventtap.new({
    events.flagsChanged, events.keyDown, events.leftMouseDown,
    events.rightMouseDown, events.otherMouseDown, events.scrollWheel,
}, function(event)
    if event:getType() ~= events.flagsChanged or event:getKeyCode() ~= rightCommand then
        commandDownAt, lastTapAt = nil, nil
        return false
    end

    local now = hs.timer.absoluteTime() / 1e9
    local flags = event:getFlags()
    if flags:containExactly({"cmd"}) then
        commandDownAt = now
    elseif flags:containExactly({}) and commandDownAt and now - commandDownAt <= tapInterval then
        if lastTapAt and now - lastTapAt <= tapInterval then
            lastTapAt = nil
            if not hs.application.launchOrFocusByBundleID(ORCA_BUNDLE_ID) then
                hs.alert.show("Could not open Orca")
            end
        else
            lastTapAt = now
        end
        commandDownAt = nil
    else
        commandDownAt, lastTapAt = nil, nil
    end

    return false
end):start()
