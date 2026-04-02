#!/bin/bash

# 1. Lấy mức âm lượng hiện tại
volume=$(pactl get-sink-volume @DEFAULT_SINK@ | grep -Po '[0-9]+(?=%)' | head -n 1)
mute=$(pactl get-sink-mute @DEFAULT_SINK@ | grep -o 'yes')

# 2. Chọn icon dựa trên mức âm lượng hoặc trạng thái tắt tiếng
if [ "$mute" == "yes" ] || [ "$volume" -eq 0 ]; then
    icon="audio-volume-muted-symbolic"
    msg="Volume: Muted"
elif [ "$volume" -lt 30 ]; then
    icon="audio-volume-low-symbolic"
    msg="Volume: $volume%"
elif [ "$volume" -lt 70 ]; then
    icon="audio-volume-medium-symbolic"
    msg="Volume: $volume%"
else
    icon="audio-volume-high-symbolic"
    msg="Volume: $volume%"
fi

# 3. Gửi thông báo đến Dunst
# -h int:value:"$volume" -> Hiện thanh progress
# -h string:x-dunst-stack-tag:vol -> Ghi đè thông báo cũ có cùng tag 'vol'
# -i "$icon" -> Hiển thị icon hệ thống
notify-send "$msg" -h int:value:"$volume" -h string:x-dunst-stack-tag:vol -i "$icon" -t 1500
