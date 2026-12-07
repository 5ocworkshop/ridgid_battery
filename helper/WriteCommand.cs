// <FILE>helper/WriteCommand.cs</FILE> - <DESC>Connect to one BLE device, subscribe to optional notifications, write a GATT characteristic, and emit responses.</DESC>
// <VERS>VERSION: 0.1.0</VERS>
// <WCTX>Helper contract v2: generic protocol-agnostic GATT write and notification capture.</WCTX>
// <CLOG>Created WriteCommand with optional wake handshake, CCCD notification subscription, WriteWithResponse, idle-gap wait, and optional post-write read.</CLOG>
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Threading;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.GenericAttributeProfile;
using Windows.Foundation;

namespace RidgidBleBridge
{
    internal static class WriteCommand
    {
        public static void Run(
            ulong address,
            Guid serviceUuid,
            Guid charUuid,
            byte[] payload,
            byte[] handshake,
            Guid? notifyCharUuid,
            int notifyWaitMs,
            int notifyMax,
            Guid? responseCharUuid,
            int timeoutMs)
        {
            RadioCheck.Require(timeoutMs);
            string hexAddr = address.ToString("X12", CultureInfo.InvariantCulture);
            BluetoothLEDevice dev = WinRt.Await(
                BluetoothLEDevice.FromBluetoothAddressAsync(address), timeoutMs, "open device " + hexAddr);
            if (dev == null)
                throw BridgeFailure.NotFound("no Bluetooth LE device " + hexAddr + " known to Windows or in range");

            GattDeviceService svc = null;
            GattCharacteristic notifyChar = null;
            TypedEventHandler<GattCharacteristic, GattValueChangedEventArgs> handler = null;
            try
            {
                GattDeviceServicesResult sr = WinRt.Await(
                    dev.GetGattServicesForUuidAsync(serviceUuid, BluetoothCacheMode.Uncached),
                    timeoutMs, "discover service " + serviceUuid);
                if (sr.Status == GattCommunicationStatus.Unreachable)
                    throw BridgeFailure.NotFound("device " + hexAddr + " is unreachable (asleep or out of range)");
                if (sr.Status != GattCommunicationStatus.Success || sr.Services.Count == 0)
                    throw BridgeFailure.Gatt("service " + serviceUuid + " unavailable: " + sr.Status);
                svc = sr.Services[0];

                new JsonLine("device").Str("address", hexAddr).Str("name", dev.Name ?? "")
                    .Str("connection", dev.ConnectionStatus.ToString()).Emit();

                GattCharacteristicsResult cr = WinRt.Await(
                    svc.GetCharacteristicsAsync(BluetoothCacheMode.Uncached),
                    timeoutMs, "characteristics of " + serviceUuid);
                if (cr.Status != GattCommunicationStatus.Success)
                    throw BridgeFailure.Gatt("characteristic discovery failed: " + cr.Status);

                GattCharacteristic writeChar = FindChar(cr.Characteristics, charUuid);
                if (writeChar == null)
                    throw BridgeFailure.Gatt("write characteristic " + charUuid + " not found");
                if (notifyCharUuid.HasValue)
                {
                    notifyChar = FindChar(cr.Characteristics, notifyCharUuid.Value);
                    if (notifyChar == null)
                        throw BridgeFailure.Gatt("notify characteristic " + notifyCharUuid.Value + " not found");
                }
                GattCharacteristic responseChar = null;
                if (responseCharUuid.HasValue)
                {
                    responseChar = FindChar(cr.Characteristics, responseCharUuid.Value);
                    if (responseChar == null)
                        throw BridgeFailure.Gatt("response characteristic " + responseCharUuid.Value + " not found");
                }

                var notifyLock = new object();
                int notifyCount = 0;
                long lastNotifyMs = -1;
                var clock = Stopwatch.StartNew();

                if (notifyChar != null)
                {
                    handler = delegate(GattCharacteristic sender, GattValueChangedEventArgs e)
                    {
                        byte[] bytes = WinRt.ToBytes(e.CharacteristicValue);
                        new JsonLine("notify")
                            .Str("ts", JsonLine.UtcNow())
                            .Str("uuid", sender.Uuid.ToString("D"))
                            .Str("value", JsonLine.Hex(bytes) ?? "")
                            .Emit();
                        lock (notifyLock)
                        {
                            notifyCount++;
                            lastNotifyMs = clock.ElapsedMilliseconds;
                        }
                    };
                    notifyChar.ValueChanged += handler;
                    GattCommunicationStatus cccd = WinRt.Await(
                        notifyChar.WriteClientCharacteristicConfigurationDescriptorAsync(
                            GattClientCharacteristicConfigurationDescriptorValue.Notify),
                        timeoutMs, "enable notifications on " + notifyChar.Uuid);
                    if (cccd != GattCommunicationStatus.Success)
                        throw BridgeFailure.Gatt("subscribe notify failed on " + notifyChar.Uuid + ": " + cccd);
                }

                if (handshake != null && handshake.Length > 0)
                {
                    GattWriteResult hr = WinRt.Await(
                        writeChar.WriteValueWithResultAsync(WinRt.ToBuffer(handshake), GattWriteOption.WriteWithResponse),
                        timeoutMs, "write handshake " + charUuid);
                    if (hr.Status != GattCommunicationStatus.Success)
                        throw BridgeFailure.Gatt("handshake write failed: " + hr.Status);
                    Thread.Sleep(150);
                }

                GattWriteResult wr = WinRt.Await(
                    writeChar.WriteValueWithResultAsync(WinRt.ToBuffer(payload), GattWriteOption.WriteWithResponse),
                    timeoutMs, "write " + charUuid);
                new JsonLine("write")
                    .Str("service", serviceUuid.ToString("D"))
                    .Str("uuid", charUuid.ToString("D"))
                    .Str("status", wr.Status.ToString())
                    .Int("bytes", payload.Length)
                    .Emit();
                if (wr.Status != GattCommunicationStatus.Success)
                    throw BridgeFailure.Gatt("write failed on " + charUuid + ": " + wr.Status);

                if (notifyChar != null && notifyWaitMs > 0)
                {
                    long waitStart = clock.ElapsedMilliseconds;
                    while (clock.ElapsedMilliseconds - waitStart < notifyWaitMs)
                    {
                        int count;
                        long last;
                        lock (notifyLock)
                        {
                            count = notifyCount;
                            last = lastNotifyMs;
                        }
                        if (notifyMax > 0 && count >= notifyMax) break;
                        if (notifyMax == 0 && count > 0 && (clock.ElapsedMilliseconds - last) >= 500) break;
                        Thread.Sleep(25);
                    }
                }

                if (responseChar != null)
                {
                    GattReadResult rr = WinRt.Await(
                        responseChar.ReadValueAsync(BluetoothCacheMode.Uncached),
                        timeoutMs, "read response " + responseChar.Uuid);
                    string val = rr.Status == GattCommunicationStatus.Success && rr.Value != null
                        ? JsonLine.Hex(WinRt.ToBytes(rr.Value))
                        : null;
                    new JsonLine("char")
                        .Str("service", serviceUuid.ToString("D"))
                        .Str("uuid", responseChar.Uuid.ToString("D"))
                        .Int("handle", responseChar.AttributeHandle)
                        .Raw("props", JsonLine.StrArray(Flags(responseChar.CharacteristicProperties)))
                        .Str("status", rr.Status.ToString())
                        .Str("value", val)
                        .Emit();
                }
            }
            finally
            {
                if (notifyChar != null)
                {
                    if (handler != null) notifyChar.ValueChanged -= handler;
                    try
                    {
                        WinRt.Await(
                            notifyChar.WriteClientCharacteristicConfigurationDescriptorAsync(
                                GattClientCharacteristicConfigurationDescriptorValue.None),
                            2000, "disable notifications");
                    }
                    catch { }
                }
                if (svc != null) svc.Dispose();
                dev.Dispose();
            }
        }

        private static GattCharacteristic FindChar(IReadOnlyList<GattCharacteristic> chars, Guid uuid)
        {
            foreach (GattCharacteristic c in chars)
            {
                if (c.Uuid == uuid) return c;
            }
            return null;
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
// <FILE>helper/WriteCommand.cs</FILE> - <DESC>Connect to one BLE device, subscribe to optional notifications, write a GATT characteristic, and emit responses.</DESC>
// <VERS>END OF VERSION: 0.1.0</VERS>
