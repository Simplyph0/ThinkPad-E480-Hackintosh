// Used with the _OSI -> XOSI rename. Under macOS, answer yes to the Windows
// versions this firmware checks for; any other OS gets the real _OSI.
DefinitionBlock ("", "SSDT", 2, "E480", "XOSI", 0x00001000)
{
    Method (XOSI, 1, NotSerialized)
    {
        If (_OSI ("Darwin"))
        {
            Local0 = Package ()
            {
                "Windows 2001", "Windows 2001 SP1", "Windows 2001 SP2",
                "Windows 2006", "Windows 2009", "Windows 2012",
                "Windows 2013", "Windows 2015"
            }
            Return (LNotEqual (Match (Local0, MEQ, Arg0, MTR, Zero, Zero), Ones))
        }
        Return (_OSI (Arg0))
    }
}
