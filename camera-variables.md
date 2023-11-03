{
  'ColourGains': (libcamera.ControlId(15, ColourGains, ControlType.Float), libcamera.ControlInfo([0.000000..32.000000])),
  'Saturation': (libcamera.ControlId(17, Saturation, ControlType.Float), libcamera.ControlInfo([0.000000..32.000000])), 
  'Contrast': (libcamera.ControlId(10, Contrast, ControlType.Float), libcamera.ControlInfo([0.000000..32.000000])),
  'Sharpness': (libcamera.ControlId(19, Sharpness, ControlType.Float), libcamera.ControlInfo([0.000000..16.000000])),
  
  'AfMetering': (libcamera.ControlId(31, AfMetering, ControlType.Integer32), libcamera.ControlInfo([0..1])), 
  'AnalogueGain': (libcamera.ControlId(8, AnalogueGain, ControlType.Float), libcamera.ControlInfo([1.000000..16.000000])), 
  'AeMeteringMode': (libcamera.ControlId(3, AeMeteringMode, ControlType.Integer32), libcamera.ControlInfo([0..3])), 
  'AfMode': (libcamera.ControlId(28, AfMode, ControlType.Integer32), libcamera.ControlInfo([0..2])), 
  'AeConstraintMode': (libcamera.ControlId(4, AeConstraintMode, ControlType.Integer32), libcamera.ControlInfo([0..3])), 
  'AeEnable': (libcamera.ControlId(1, AeEnable, ControlType.Bool), libcamera.ControlInfo([false..true])), 
  'ExposureTime': (libcamera.ControlId(7, ExposureTime, ControlType.Integer32), libcamera.ControlInfo([282..0])), 
  'AfPause': (libcamera.ControlId(34, AfPause, ControlType.Integer32), libcamera.ControlInfo([0..2])), 
  'AfRange': (libcamera.ControlId(29, AfRange, ControlType.Integer32), libcamera.ControlInfo([0..2])), 
  'NoiseReductionMode': (libcamera.ControlId(39, NoiseReductionMode, ControlType.Integer32), libcamera.ControlInfo([0..4])), 
  'ScalerCrop': (libcamera.ControlId(22, ScalerCrop, ControlType.Rectangle), libcamera.ControlInfo([(408, 674)/128x128..(408, 674)/3840x2160])), 
  
  'AwbEnable': (libcamera.ControlId(12, AwbEnable, ControlType.Bool), libcamera.ControlInfo([false..true])), 
  'FrameDurationLimits': (libcamera.ControlId(25, FrameDurationLimits, ControlType.Integer64), libcamera.ControlInfo([16654..118430549])), 
  'ExposureValue': (libcamera.ControlId(6, ExposureValue, ControlType.Float), libcamera.ControlInfo([-8.000000..8.000000])), 
  'AwbMode': (libcamera.ControlId(13, AwbMode, ControlType.Integer32), libcamera.ControlInfo([0..7])), 
  'AeExposureMode': (libcamera.ControlId(5, AeExposureMode, ControlType.Integer32), libcamera.ControlInfo([0..3])), 
  'AfSpeed': (libcamera.ControlId(30, AfSpeed, ControlType.Integer32), libcamera.ControlInfo([0..1])), 
  'AfTrigger': (libcamera.ControlId(33, AfTrigger, ControlType.Integer32), libcamera.ControlInfo([0..1])), 
  'AfWindows': (libcamera.ControlId(32, AfWindows, ControlType.Rectangle), libcamera.ControlInfo([(0, 0)/0x0..(65535, 65535)/65535x65535])), 
  'Brightness': (libcamera.ControlId(9, Brightness, ControlType.Float), libcamera.ControlInfo([-1.000000..1.000000])), 
  'LensPosition': (libcamera.ControlId(35, LensPosition, ControlType.Float), libcamera.ControlInfo([0.000000..32.000000]))
}