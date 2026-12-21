# MacBook Air (profile shangkuei-air). inventoryId keeps the hardware inventory name.
{
  inventoryId = "laptop-01";
  role = "reference";
  username = "shangkuei";
  homeDirectory = "/Users/shangkuei";
  system = "aarch64-darwin";
  # Exact stored types/domains observed on this laptop on 2026-11-23.
  # Native trackpad options write both domains and coerce Clicking/Dragging
  # integers into booleans; explicit domains preserve current state instead.
  desktopDefaults.CustomUserPreferences = {
    "com.apple.AppleMultitouchTrackpad" = {
      Clicking = 0;
      Dragging = 0;
      TrackpadRightClick = true;
      TrackpadThreeFingerDrag = false;
      TrackpadThreeFingerTapGesture = 0;
      FirstClickThreshold = 1;
      SecondClickThreshold = 1;
    };
    "com.apple.driver.AppleBluetoothMultitouch.trackpad" = {
      Clicking = 0;
      Dragging = 0;
      TrackpadRightClick = true;
      TrackpadThreeFingerDrag = false;
      TrackpadThreeFingerTapGesture = 0;
      # Thresholds were unset here: do not infer or write them.
    };
  };
}
