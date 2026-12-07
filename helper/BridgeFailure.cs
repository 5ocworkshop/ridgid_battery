// <FILE>helper/BridgeFailure.cs</FILE> - <DESC>Categorized failure carrying a contract v1 error code and exit code.</DESC>
// <VERS>VERSION: 0.1.0</VERS>
// <WCTX>Slice 1 (scan).</WCTX>
// <CLOG>Created failure type (await helper lives in WinRt.cs).</CLOG>
using System;

namespace RidgidBleBridge
{
    internal sealed class BridgeFailure : Exception
    {
        public readonly string Code;
        public readonly int ExitCode;

        public BridgeFailure(string code, int exitCode, string message) : base(message)
        {
            Code = code;
            ExitCode = exitCode;
        }

        public static BridgeFailure BadArgs(string message) { return new BridgeFailure("bad_args", 2, message); }
        public static BridgeFailure NotFound(string message) { return new BridgeFailure("device_not_found", 3, message); }
        public static BridgeFailure Radio(string message) { return new BridgeFailure("radio_unavailable", 3, message); }
        public static BridgeFailure Gatt(string message) { return new BridgeFailure("gatt_failed", 4, message); }
    }
}
// <FILE>helper/BridgeFailure.cs</FILE> - <DESC>Categorized failure carrying a contract v1 error code and exit code.</DESC>
// <VERS>END OF VERSION: 0.1.0</VERS>
