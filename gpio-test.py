import RPi.GPIO as GPIO
import time

# Set the mode to use the GPIO number, not the pin number
GPIO.setmode(GPIO.BCM)

# GPIO 17 is set as an input and uses the internal pull-down resistor
GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

try:
    while True:
        # Check the state of the switch
        switch_state = GPIO.input(17)

        if switch_state == True:  # The switch connects to 3.3V, so 'True' means it's pressed
            print("Switch is pressed!")
        else:
            print("Switch is not pressed.")

        time.sleep(1)

except KeyboardInterrupt:
    GPIO.cleanup()
