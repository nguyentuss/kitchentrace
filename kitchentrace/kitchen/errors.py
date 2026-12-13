"""The errors of the domain rules. The message of each error is user text."""


class RuleError(Exception):
    pass


class EmptyLink(RuleError):
    """A delivery, a batch, or a serving has no link to the step before."""


class LotNotUsable(RuleError):
    """A lot is held or discarded."""


class BatchNotServable(RuleError):
    """A batch uses a lot that is held or discarded."""


class IncidentNotOpen(RuleError):
    """The incident is closed."""


class HoldStillActive(RuleError):
    """The incident has a hold that did not end."""


class HoldNotActive(RuleError):
    pass
