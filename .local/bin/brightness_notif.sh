#!/bin/bash

# 1. Lấy phần trăm độ sáng hiện tại (dùng brightnessctl)
# Lệnh này lấy giá trị hiện tại chia cho giá trị tối đa để ra %
brightness_pc=$(brightnessctl -m | cut -d, -f4 | tr -d '%')

# 2. Chọn icon dựa trên mức độ sáng (Sử dụng icon symbolic từ bộ Adwaita của bạn)
if [ "$brightness_pc" -lt 30 ]; then
    icon="display-brightness-low-symbolic"
    msg="Độ sáng: $brightness_pc%"
elif [ "$brightness_pc" -lt 70 ]; then
    icon="display-brightness-medium-symbolic"
    msg="Độ sáng: $brightness_pc%"
else
    icon="display-brightness-high-symbolic"
    msg="Độ sáng: $brightness_pc%"
fi

# 3. Gửi thông báo đến Dunst
# -h int:value:"$brightness_pc" -> Hiện thanh progress
# -h string:x-dunst-stack-tag:brightness -> Ghi đè thông báo cũ để không bị spam
# -i "$icon" -> Hiển thị icon
notify-send "$msg" -h int:value:"$brightness_pc" -h string:x-dunst-stack-tag:brightness -i "$icon" -t 1500
