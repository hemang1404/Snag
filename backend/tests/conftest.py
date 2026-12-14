import os

# The suite must not call a real model: the agent is off unless a test injects a scripted one.
os.environ["SNAG_AGENT"] = "off"
