// <FILE>helper/RadioCheck.cs</FILE> - <DESC>Verify a Bluetooth LE radio exists and is on before scanning or reading.</DESC>
// <VERS>VERSION: 0.1.0</VERS>
// <WCTX>Slice 1 (scan).</WCTX>
// <CLOG>Created default-adapter and radio-state check.</CLOG>
using Windows.Devices.Bluetooth;
using Windows.Devices.Radios;

namespace RidgidBleBridge
{
    internal static class RadioCheck
    {
        public static void Require(int timeoutMs)
        {
            BluetoothAdapter adapter = WinRt.Await(BluetoothAdapter.GetDefaultAsync(), timeoutMs, "get Bluetooth adapter");
            if (adapter == null) throw BridgeFailure.Radio("no Bluetooth adapter found in Windows");
            if (!adapter.IsLowEnergySupported) throw BridgeFailure.Radio("Bluetooth adapter does not support LE");
            Radio radio = WinRt.Await(adapter.GetRadioAsync(), timeoutMs, "get Bluetooth radio");
            if (radio != null && radio.State != RadioState.On)
                throw BridgeFailure.Radio("Bluetooth radio is " + radio.State + "; turn Bluetooth on in Windows");
        }
    }
}
// <FILE>helper/RadioCheck.cs</FILE> - <DESC>Verify a Bluetooth LE radio exists and is on before scanning or reading.</DESC>
// <VERS>END OF VERSION: 0.1.0</VERS>
