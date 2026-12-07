// <FILE>helper/Program.cs</FILE> - <DESC>Entry point: parse argv, frame output with hello/end, map failures to error lines.</DESC>
// <VERS>VERSION: 0.1.0</VERS>
// <WCTX>Slice 1 (scan) and slice 2 (read). Contract: docs/ARCHITECTURE.md (helper contract v1).</WCTX>
// <CLOG>Created command dispatch and categorized catchall.</CLOG>
using System;
using System.Globalization;
using System.Text;

namespace RigidBleBridge
{
    internal static class Program
    {
        private const string Version = "0.1.0";
        private const string Usage =
            "usage: rigid-ble-bridge scan --seconds N\n" +
            "       rigid-ble-bridge read --address HEX12 [--timeout-ms N]\n" +
            "Emits contract v1 JSON lines on stdout. Read-only: never writes to devices.";

        private static int Main(string[] args)
        {
            Console.OutputEncoding = new UTF8Encoding(false);
            if (args.Length == 0 || args[0] == "--help" || args[0] == "-h")
            {
                Console.Error.WriteLine(Usage);
                return args.Length == 0 ? 2 : 0;
            }
            new JsonLine("hello").Int("schema", 1).Str("helper", "rigid-ble-bridge").Str("version", Version).Emit();
            try
            {
                switch (args[0])
                {
                    case "scan":
                        ScanCommand.Run(IntOpt(args, "--seconds", -1, 0, 3600));
                        break;
                    case "read":
                        ReadCommand.Run(AddressOpt(args), IntOpt(args, "--timeout-ms", 15000, 1000, 120000));
                        break;
                    default:
                        throw BridgeFailure.BadArgs("unknown command '" + args[0] + "'\n" + Usage);
                }
                new JsonLine("end").Bool("ok", true).Emit();
                return 0;
            }
            catch (BridgeFailure f)
            {
                new JsonLine("error").Str("code", f.Code).Str("message", f.Message).Emit();
                return f.ExitCode;
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine(ex.ToString());
                Exception root = ex is AggregateException && ex.InnerException != null ? ex.InnerException : ex;
                new JsonLine("error").Str("code", "internal").Str("message", root.GetType().Name + ": " + root.Message).Emit();
                return 1;
            }
        }

        private static string Opt(string[] args, string name)
        {
            for (int i = 1; i < args.Length; i++)
            {
                if (args[i] == name)
                {
                    if (i + 1 >= args.Length) throw BridgeFailure.BadArgs(name + " needs a value");
                    return args[i + 1];
                }
            }
            return null;
        }

        private static int IntOpt(string[] args, string name, int dflt, int min, int max)
        {
            string raw = Opt(args, name);
            if (raw == null)
            {
                if (dflt < 0) throw BridgeFailure.BadArgs(name + " is required");
                return dflt;
            }
            int v;
            if (!int.TryParse(raw, NumberStyles.Integer, CultureInfo.InvariantCulture, out v) || v < min || v > max)
                throw BridgeFailure.BadArgs(name + " must be an integer in [" + min + ", " + max + "]");
            return v;
        }

        private static ulong AddressOpt(string[] args)
        {
            string raw = Opt(args, "--address");
            ulong v;
            if (raw == null || raw.Length != 12 ||
                !ulong.TryParse(raw, NumberStyles.HexNumber, CultureInfo.InvariantCulture, out v))
                throw BridgeFailure.BadArgs("--address must be 12 hex digits, e.g. F8F005000001");
            return v;
        }
    }
}
// <FILE>helper/Program.cs</FILE> - <DESC>Entry point: parse argv, frame output with hello/end, map failures to error lines.</DESC>
// <VERS>END OF VERSION: 0.1.0</VERS>
