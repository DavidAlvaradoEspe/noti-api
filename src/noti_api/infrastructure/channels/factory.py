from noti_api.application.notifications.channels import Channel
from noti_api.application.notifications.types import ChannelType
from noti_api.infrastructure.channels.push import PushChannel
from noti_api.infrastructure.channels.sms import SMSChannel


class ChannelFactory:
    """Factory to retrieve stateless Channel implementations by ChannelType."""

    _channels: dict[ChannelType, type[Channel]] = {
        ChannelType.SMS: SMSChannel,
        ChannelType.PUSH: PushChannel,
    }

    @classmethod
    def get_channel(cls, channel_type: ChannelType) -> Channel:
        """Returns an instance of the requested Channel.

        Raises:
            ValueError: If the channel type has no registered implementation.
        """
        channel_class = cls._channels.get(channel_type)
        if not channel_class:
            raise ValueError(
                f"No channel implementation registered for '{channel_type}'"
            )
        return channel_class()
