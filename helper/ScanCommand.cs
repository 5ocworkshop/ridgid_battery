// <FILE>helper/ScanCommand.cs</FILE> - <DESC>Active BLE advertisement scan emitting one adv line per received advertisement.</DESC>
// <VERS>VERSION: 0.1.0</VERS>
// <WCTX>Slice 1 (scan).</WCTX>
// <CLOG>Created timed active scan with watcher-abort detection.</CLOG>
using System.Collections.Generic;
using System.Globalization;
using System.Threading;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.Advertisement;

namespace RidgidBleBridge
{
    internal static class ScanCommand
    {
        public static void Run(int seconds)
        {
            RadioCheck.Require(10000);
            var watcher = new BluetoothLEAdvertisementWatcher();
            watcher.ScanningMode = BluetoothLEScanningMode.Active;
            var stopped = new ManualResetEvent(false);
            BluetoothError stopError = BluetoothError.Success;
            watcher.Received += (s, e) => Emit(e);
            watcher.Stopped += (s, e) => { stopError = e.Error; stopped.Set(); };
            watcher.Start();
            bool abortedEarly = stopped.WaitOne(seconds * 1000);
            watcher.Stop();
            stopped.WaitOne(5000);
            if (abortedEarly || stopError != BluetoothError.Success)
            {
                if (stopError == BluetoothError.RadioNotAvailable)
                    throw BridgeFailure.Radio("scan aborted: radio not available");
                throw BridgeFailure.Gatt("scan aborted by Windows: " + stopError);
            }
        }

        private static void Emit(BluetoothLEAdvertisementReceivedEventArgs e)
        {
            var uuids = new List<string>();
            foreach (var u in e.Advertisement.ServiceUuids) uuids.Add(u.ToString("D"));
            var mfg = new List<string>();
            foreach (var m in e.Advertisement.ManufacturerData)
            {
                mfg.Add(new JsonLine("mfg").Int("company", m.CompanyId).Str("data", JsonLine.Hex(WinRt.ToBytes(m.Data)))
                    .Render().Replace("\"type\":\"mfg\",", ""));
            }
            new JsonLine("adv")
                .Str("ts", JsonLine.UtcNow())
                .Str("address", e.BluetoothAddress.ToString("X12", CultureInfo.InvariantCulture))
                .Int("rssi", e.RawSignalStrengthInDBm)
                .Str("name", e.Advertisement.LocalName ?? "")
                .Str("adv_type", e.AdvertisementType.ToString())
                .Raw("service_uuids", JsonLine.StrArray(uuids))
                .Raw("manufacturer", "[" + string.Join(",", mfg) + "]")
                .Emit();
        }
    }
}
// <FILE>helper/ScanCommand.cs</FILE> - <DESC>Active BLE advertisement scan emitting one adv line per received advertisement.</DESC>
// <VERS>END OF VERSION: 0.1.0</VERS>
