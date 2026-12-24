// CPU power management (XCPM) for \_PR.PR00. Needed up to macOS 11, harmless later.
DefinitionBlock ("", "SSDT", 2, "E480", "CpuPlug", 0x00001000)
{
    External (\_PR.PR00, ProcessorObj)
    Scope (\_PR.PR00)
    {
        If (_OSI ("Darwin"))
        {
            Method (_DSM, 4, NotSerialized)
            {
                If (LEqual (Arg2, Zero)) { Return (Buffer (One) { 0x03 }) }
                Return (Package (0x02) { "plugin-type", One })
            }
        }
    }
}
