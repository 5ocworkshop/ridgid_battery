// <FILE>helper/Program.cs</FILE> - <DESC>Entry point: parse argv, frame output with hello/end, map failures to error lines.</DESC>
// <VERS>VERSION: 0.2.0</VERS>
// <WCTX>Helper contract v2: add generic GATT write subcommand.</WCTX>
// <CLOG>Bumped schema to 2, version to 0.2.0, and wired write command parsing (service, char, value, handshake, notify, response).</CLOG>
using System;
using System.Globalization;
using System.Text;

namespace RidgidBleBridge
{
    internal static class Program
    {
        private const string Version = "0.2.0";
        private const string Usage =
            "usage: ridgid-ble-bridge scan --seconds N\n" +
            "       ridgid-ble-bridge read --address HEX12 [--timeout-ms N]\n" +
            "       ridgid-ble-bridge write --address HEX12 --service UUID --char UUID --value HEX\n" +
            "                              [--handshake HEX] [--notify-char UUID] [--notify-wait-ms N]\n" +
            "                              [--notify-max N] [--response-char UUID] [--timeout-ms N]\n" +
            "Emits contract v2 JSON lines on stdout.";

        private static int Main(string[] args)
        {
            Console.OutputEncoding = new UTF8Encoding(false);
            if (args.Length == 0 || args[0] == "--help" || args[0] == "-h")
            {
                Console.Error.WriteLine(Usage);
                return args.Length == 0 ? 2 : 0;
            }
            new JsonLine("hello").Int("schema", 2).Str("helper", "ridgid-ble-bridge").Str("version", Version).Emit();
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
                    case "write":
                        WriteCommand.Run(
                            AddressOpt(args),
                            GuidOpt(args, "--service", true).Value,
                            GuidOpt(args, "--char", true).Value,
                            HexOpt(args, "--value", true),
                            HexOpt(args, "--handshake", false),
                            GuidOpt(args, "--notify-char", false),
                            IntOpt(args, "--notify-wait-ms", 2000, 0, 60000),
                            IntOpt(args, "--notify-max", 2, 0, 1000),
                            GuidOpt(args, "--response-char", false),
                            IntOpt(args, "--timeout-ms", 15000, 1000, 120000));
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

        private static Guid? GuidOpt(string[] args, string name, bool required)
        {
            string raw = Opt(args, name);
            if (raw == null)
            {
                if (required) throw BridgeFailure.BadArgs(name + " is required");
                return null;
            }
            Guid g;
            if (!Guid.TryParse(raw, out g))
                throw BridgeFailure.BadArgs(name + " must be a valid UUID");
            return g;
        }

        private static byte[] HexOpt(string[] args, string name, bool required)
        {
            string raw = Opt(args, name);
            if (raw == null)
            {
                if (required) throw BridgeFailure.BadArgs(name + " is required");
                return null;
            }
            if (raw.Length == 0 || (raw.Length % 2) != 0)
                throw BridgeFailure.BadArgs(name + " must be non-empty even-length hex");
            var buf = new byte[raw.Length / 2];
            for (int i = 0; i < buf.Length; i++)
            {
                byte b;
                if (!byte.TryParse(raw.Substring(i * 2, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out b))
                    throw BridgeFailure.BadArgs(name + " contains invalid hex at byte " + i);
                buf[i] = b;
            }
            return buf;
        }
    }
}
// <FILE>helper/Program.cs</FILE> - <DESC>Entry point: parse argv, frame output with hello/end, map failures to error lines.</DESC>
// <VERS>END OF VERSION: 0.2.0</VERS>
