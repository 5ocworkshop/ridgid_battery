// <FILE>helper/WinRt.cs</FILE> - <DESC>WinRT interop helpers usable with only the split WinMetadata (no SDK union Windows.winmd).</DESC>
// <VERS>VERSION: 0.1.0</VERS>
// <WCTX>Slice 1 (scan): System.Runtime.WindowsRuntime extensions (AsTask/ToArray) need the SDK-only union metadata, so they are avoided.</WCTX>
// <CLOG>Created blocking await-with-timeout via Completed callback and IBuffer-to-bytes via DataReader.</CLOG>
using System.Threading;
using Windows.Foundation;
using Windows.Storage.Streams;

namespace RigidBleBridge
{
    internal static class WinRt
    {
        /// <summary>Block until a WinRT async operation finishes; timeout or cancel is a GATT failure.</summary>
        public static T Await<T>(IAsyncOperation<T> op, int timeoutMs, string what)
        {
            using (var done = new ManualResetEvent(false))
            {
                op.Completed = (info, status) => done.Set();
                if (op.Status == AsyncStatus.Started && !done.WaitOne(timeoutMs))
                {
                    op.Cancel();
                    throw BridgeFailure.Gatt("timed out after " + timeoutMs + " ms: " + what);
                }
            }
            switch (op.Status)
            {
                case AsyncStatus.Completed:
                    return op.GetResults();
                case AsyncStatus.Error:
                    throw BridgeFailure.Gatt(what + " failed: " + op.ErrorCode.Message);
                default:
                    throw BridgeFailure.Gatt(what + " ended with status " + op.Status);
            }
        }

        public static byte[] ToBytes(IBuffer buffer)
        {
            if (buffer == null) return null;
            var bytes = new byte[buffer.Length];
            if (bytes.Length > 0)
            {
                DataReader reader = DataReader.FromBuffer(buffer);
                reader.ReadBytes(bytes);
            }
            return bytes;
        }
    }
}
// <FILE>helper/WinRt.cs</FILE> - <DESC>WinRT interop helpers usable with only the split WinMetadata (no SDK union Windows.winmd).</DESC>
// <VERS>END OF VERSION: 0.1.0</VERS>
