#!/usr/bin/env bash

DIR="$HOME/.screenlayout"
STATE_FILE="$HOME/.screenlayout/.last_run"

# Icon để hiển thị thông báo
ICON_DISPLAY="video-display-symbolic"

mapfile -t FILES < <(find "$DIR" -maxdepth 1 -type f ! -name ".last_run" | sort)

if [ ${#FILES[@]} -eq 0 ]; then
    notify-send "Lỗi Màn Hình" "Không tìm thấy script nào trong $DIR" -i dialog-error
    exit 1
fi

# Kiểm tra HDMI
if ! xrandr | grep -q "^HDMI.* connected"; then
    FILENAME=$(basename "${FILES[0]}")
    notify-send "Chế độ mặc định" "Không có HDMI. Đang chạy: $FILENAME" -i "$ICON_DISPLAY"
    bash "${FILES[0]}"
    exit 0
fi

# Có HDMI → chạy luân phiên
if [ -f "$STATE_FILE" ]; then
    LAST=$(cat "$STATE_FILE")
else
    LAST=-1
fi

NEXT=$(( (LAST + 1) % ${#FILES[@]} ))
FILENAME=$(basename "${FILES[$NEXT]}")

# Gửi thông báo khi chuyển đổi màn hình
notify-send "Chuyển cấu hình màn hình" "Đang áp dụng: $FILENAME" -i "$ICON_DISPLAY"

bash "${FILES[$NEXT]}"
echo "$NEXT" > "$STATE_FILE"
