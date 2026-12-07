// <FILE>helper/ReadCommand.cs</FILE> - <DESC>Connect to one device, enumerate GATT, and READ every readable characteristic (never writes).</DESC>
// <VERS>VERSION: 0.1.0</VERS>
// <WCTX>Slice 2 (read). Read-only by construction: no write API is referenced.</WCTX>
// <CLOG>Created uncached GATT enumeration and read with device disposal to release the link.</CLOG>
using System;
using System.Collections.Generic;
using System.Globalization;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.GenericAttributeProfile;

namespace RidgidBleBridge
{
    internal static class ReadCommand
    {
        public static void Run(ulong address, int timeoutMs)
        {
            RadioCheck.Require(timeoutMs);
            string hexAddr = address.ToString("X12", CultureInfo.InvariantCulture);
            BluetoothLEDevice dev = WinRt.Await(
                BluetoothLEDevice.FromBluetoothAddressAsync(address), timeoutMs, "open device " + hexAddr);
            if (dev == null) throw BridgeFailure.NotFound("no Bluetooth LE device " + hexAddr + " known to Windows or in range");
            try
            {
                GattDeviceServicesResult sr = WinRt.Await(
                    dev.GetGattServicesAsync(BluetoothCacheMode.Uncached), timeoutMs, "discover services");
                if (sr.Status == GattCommunicationStatus.Unreachable)
                    throw BridgeFailure.NotFound("device " + hexAddr + " is unreachable (asleep or out of range)");
                if (sr.Status != GattCommunicationStatus.Success)
                    throw BridgeFailure.Gatt("service discovery failed: " + sr.Status);
                new JsonLine("device").Str("address", hexAddr).Str("name", dev.Name ?? "")
                    .Str("connection", dev.ConnectionStatus.ToString()).Emit();
                foreach (GattDeviceService svc in sr.Services)
                {
                    ReadService(svc, timeoutMs);
                }
            }
            finally
            {
                dev.Dispose();
            }
        }

        private static void ReadService(GattDeviceService svc, int timeoutMs)
        {
            GattCharacteristicsResult cr = WinRt.Await(
                svc.GetCharacteristicsAsync(BluetoothCacheMode.Uncached), timeoutMs, "characteristics of " + svc.Uuid);
            if (cr.Status != GattCommunicationStatus.Success)
                throw BridgeFailure.Gatt("characteristic discovery failed for " + svc.Uuid + ": " + cr.Status);
            foreach (GattCharacteristic c in cr.Characteristics)
            {
                string status = "NotReadable";
                string value = null;
                if ((c.CharacteristicProperties & GattCharacteristicProperties.Read) != 0)
                {
                    GattReadResult rr = WinRt.Await(
                        c.ReadValueAsync(BluetoothCacheMode.Uncached), timeoutMs, "read " + c.Uuid);
                    status = rr.Status.ToString();
                    if (rr.Status == GattCommunicationStatus.Success && rr.Value != null)
                        value = JsonLine.Hex(WinRt.ToBytes(rr.Value));
                }
                new JsonLine("char")
                    .Str("service", svc.Uuid.ToString("D"))
                    .Str("uuid", c.Uuid.ToString("D"))
                    .Int("handle", c.AttributeHandle)
                    .Raw("props", JsonLine.StrArray(Flags(c.CharacteristicProperties)))
                    .Str("status", status)
                    .Str("value", value)
                    .Emit();
            }
        }

        private static List<string> Flags(GattCharacteristicProperties props)
        {
            var names = new List<string>();
            foreach (GattCharacteristicProperties flag in Enum.GetValues(typeof(GattCharacteristicProperties)))
            {
                if (flag != GattCharacteristicProperties.None && (props & flag) == flag) names.Add(flag.ToString());
            }
            return names;
        }
    }
}
// <FILE>helper/ReadCommand.cs</FILE> - <DESC>Connect to one device, enumerate GATT, and READ every readable characteristic (never writes).</DESC>
// <VERS>END OF VERSION: 0.1.0</VERS>
