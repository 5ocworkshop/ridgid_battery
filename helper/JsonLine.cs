// <FILE>helper/JsonLine.cs</FILE> - <DESC>Minimal JSON object builder and thread-safe line emitter for contract v1.</DESC>
// <VERS>VERSION: 0.1.0</VERS>
// <WCTX>Slice 1 (scan): in-box csc (C# 5), no JSON library available without installs.</WCTX>
// <CLOG>Created string escaping, object builder, and locked stdout emitter.</CLOG>
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace RidgidBleBridge
{
    /// <summary>Builds one flat JSON object; values are pre-rendered JSON fragments.</summary>
    internal sealed class JsonLine
    {
        private static readonly object OutLock = new object();
        private readonly List<string> _parts = new List<string>();

        public JsonLine(string type) { Str("type", type); }

        public JsonLine Str(string key, string value)
        {
            _parts.Add(Quote(key) + ":" + (value == null ? "null" : Quote(value)));
            return this;
        }

        public JsonLine Int(string key, long value)
        {
            _parts.Add(Quote(key) + ":" + value.ToString(CultureInfo.InvariantCulture));
            return this;
        }

        public JsonLine Bool(string key, bool value)
        {
            _parts.Add(Quote(key) + ":" + (value ? "true" : "false"));
            return this;
        }

        public JsonLine Raw(string key, string json)
        {
            _parts.Add(Quote(key) + ":" + json);
            return this;
        }

        public static string StrArray(IEnumerable<string> values)
        {
            var items = new List<string>();
            foreach (var v in values) items.Add(Quote(v));
            return "[" + string.Join(",", items) + "]";
        }

        public static string Hex(byte[] bytes)
        {
            if (bytes == null) return null;
            var sb = new StringBuilder(bytes.Length * 2);
            foreach (var b in bytes) sb.Append(b.ToString("x2", CultureInfo.InvariantCulture));
            return sb.ToString();
        }

        public static string UtcNow()
        {
            return DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", CultureInfo.InvariantCulture);
        }

        public string Render() { return "{" + string.Join(",", _parts) + "}"; }

        /// <summary>Writes the line atomically w.r.t. other emitters (events arrive on pool threads).</summary>
        public void Emit()
        {
            var text = Render();
            lock (OutLock)
            {
                Console.Out.Write(text);
                Console.Out.Write('\n');
                Console.Out.Flush();
            }
        }

        public static string Quote(string s)
        {
            var sb = new StringBuilder(s.Length + 2);
            sb.Append('"');
            foreach (var c in s)
            {
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        else sb.Append(c);
                        break;
                }
            }
            sb.Append('"');
            return sb.ToString();
        }
    }
}
// <FILE>helper/JsonLine.cs</FILE> - <DESC>Minimal JSON object builder and thread-safe line emitter for contract v1.</DESC>
// <VERS>END OF VERSION: 0.1.0</VERS>
