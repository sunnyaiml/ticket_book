"""
Campaign state machine.

States: IDLE -> PREWARMING -> STANDBY -> EXECUTING -> COMPLETED | ERROR
"""
from enum import Enum


class CampaignState(Enum):
    IDLE = "IDLE"
    PREWARMING = "PREWARMING"
    STANDBY = "STANDBY"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


# Valid transitions
_TRANSITIONS = {
    CampaignState.IDLE: {CampaignState.PREWARMING, CampaignState.ERROR},
    CampaignState.PREWARMING: {CampaignState.STANDBY, CampaignState.ERROR, CampaignState.IDLE},
    CampaignState.STANDBY: {CampaignState.EXECUTING, CampaignState.ERROR, CampaignState.IDLE},
    CampaignState.EXECUTING: {CampaignState.COMPLETED, CampaignState.ERROR, CampaignState.IDLE},
    CampaignState.COMPLETED: {CampaignState.IDLE},
    CampaignState.ERROR: {CampaignState.IDLE},
}


class CampaignStoppedError(Exception):
    """Raised when the user stops the campaign."""
    pass


class StateMachine:
    def __init__(self, event_bus):
        self.state = CampaignState.IDLE
        self.event_bus = event_bus
        self.stopped = False

    def transition(self, new_state: CampaignState):
        if new_state not in _TRANSITIONS.get(self.state, set()):
            raise ValueError(f"Invalid transition: {self.state.value} -> {new_state.value}")
        old = self.state
        self.state = new_state
        self.event_bus.emit("state_change", old_state=old.value, new_state=new_state.value)

    def stop(self):
        self.stopped = True
        if self.state not in (CampaignState.IDLE, CampaignState.COMPLETED, CampaignState.ERROR):
            self.transition(CampaignState.IDLE)

    def reset(self):
        self.stopped = False
        self.state = CampaignState.IDLE

    def check_stopped(self):
        if self.stopped:
            raise CampaignStoppedError("Campaign stopped by user")
