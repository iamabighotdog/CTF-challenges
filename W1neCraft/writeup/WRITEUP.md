# W1neCraft — tìm người chơi ẩn trong một thế giới quá rộng

**Minecraft / Misc · iamabighotdog + qth24**

> A familiar face has gone missing. Can you find them before time runs out?

Vào server, gõ `/start`, rồi tìm `W1_player`. Nghe như một trò trốn tìm trong Minecraft. Vấn đề là thế giới rộng hàng chục nghìn block, thời gian mỗi lượt chỉ có **5 phút**, và server không cho biết mansion nào vừa được chọn.

Attachment có hai mod: `w1minecraft.jar` điều khiển thử thách và `w1anticheat.jar` trông như một anti-cheat bình thường. Có hai đường đến cùng một đích: suy ra vị trí người chơi bằng Randar, hoặc biến giao diện admin của anti-cheat thành một lệnh teleport chạy bởi server.

## Trước tiên, `/start` làm gì?

Giải nén [`release/W1neCraft.tar`](../release/W1neCraft.tar) sẽ thấy server Forge 1.12.2, hai JAR trong `server-template/mods/`, và `server-template/mansion.txt`. Dòng đầu của `mansion.txt` ghi seed; các dòng tiếp theo là tọa độ `(x, z)` của những Woodland Mansion ứng viên. File này cho ta **danh sách đích có thể xảy ra**, chưa cho biết đích được chọn ở lượt hiện tại.

Có thể kiểm tra nhanh những file đáng chú ý rồi trích riêng mod để xem bằng `javap` hoặc decompiler Java:

```sh
tar -tf ../release/W1neCraft.tar | grep -E 'mansion.txt|w1anticheat.jar|w1minecraft.jar'
tar -xf ../release/W1neCraft.tar W1neCraft/server-template/mods/w1anticheat.jar
javap -p -c -classpath W1neCraft/server-template/mods/w1anticheat.jar w1anticheat.SessionRegistry
```

Luồng của challenge mod có thể tóm tắt như sau:

```text
/start
  → đưa người chơi về spawn
  → chọn ngẫu nhiên một tọa độ từ mansion.txt
  → chuẩn bị khu vực tại mansion và chuyển W1_player tới đó
  → bắt đầu session có giới hạn 5 phút

mỗi player tick
  → nếu còn thời gian và cách target không quá 3 block: trả flag
```

Vì vậy, đọc seed hay tìm mọi mansion trên bản đồ vẫn chưa đủ. Ta cần xác định mansion **đang được dùng** và tới gần `W1_player` trong thời hạn. Lệnh `/w1tp <x> <z>` giúp di chuyển xa nhưng có cooldown 120 giây; với 5 phút, thử bừa từng tọa độ không phải cách đáng tin cậy.

## Hướng 1 — Randar biến item drop thành dấu vết tọa độ

Minecraft 1.12.2 dùng lại `World.rand` ở những nơi lẽ ra không nên chia sẻ trạng thái. Khi kiểm tra cấu trúc lúc load chunk, RNG có thể được đặt theo tọa độ chunk. Ngay sau đó, vị trí lẻ của một item rơi ra từ block lại dùng cùng RNG. Randar lấy các tọa độ item đủ chính xác để suy ngược trạng thái RNG, rồi tìm lần đặt trạng thái gần nhất. [Bài giải thích của nhóm Randar](https://github.com/spawnmason/randar-explanation/blob/master/README.md) trình bày chi tiết cách suy ngược này.

Đây là chỗ hai sự kiện trong challenge nối với nhau: `/start` load khu vực mansion của `W1_player`, còn ta có thể tạo item drop ở spawn để quan sát RNG sau sự kiện đó. Ta không nhìn thấy người chơi từ xa, nhưng có thể nhìn thấy hậu quả của việc server load chunk quanh họ.

Quy trình giải:

1. Vào server bằng Forge 1.12.2 có ReplayMod và bắt đầu ghi replay **trước** khi chạy `/start`.
2. Chạy `/start`. Sau đó đi quanh spawn để phát sinh chunk load và đào vài block cho item rơi ra. Ghi đủ dữ liệu, rồi dừng replay.
3. Thả file `.mcpr` vào [công cụ Randar](https://hobune.stream/randar/). Chọn hit xuất hiện quanh thời điểm bắt đầu lượt; kết quả thường là một vùng tọa độ, không phải vị trí chính xác của `W1_player`.
4. Đối chiếu vùng đó với các `(x, z)` trong `mansion.txt`. Nếu cần, dùng seed trong file với một structure viewer để kiểm tra mansion thuộc vùng nào. Thu thêm item drop nếu có nhiều ứng viên.
5. Dùng `/w1tp <x> <z>` với mansion đã xác định và tới gần `W1_player`. Khi khoảng cách tới target không quá 3 block, server gửi flag trong chat/title.

Chi tiết dễ nhầm nhất là **Randar trả về vùng chunk, không trả về trực tiếp tọa độ của người chơi**. `mansion.txt` là bước cuối để chuyển vùng ấy thành một đích có thể teleport tới. Hơn nữa, một replay có thể chứa hit từ nhiều lần load chunk; không nên coi dòng tọa độ đầu tiên là đáp án nếu nó không khớp các mansion ứng viên.

## Hướng 2 — một chiếc chest giả làm menu admin

Khi xem `w1anticheat.jar`, `/w1ac` có vẻ được bảo vệ: command yêu cầu permission level 4. Nếu chỉ thử lệnh này bằng tài khoản thường, ta không mở được bảng điều khiển. Nhưng menu còn một cửa vào khác: packet click inventory.

`SessionRegistry` chặn `CPacketClickWindow` trước handler thông thường của Minecraft. Phần quyết định có xử lý click như một thao tác admin hay không đại ý là:

```java
int index = transaction.getSlotId();
if (!ControlPanel.isManagedInventory(player)) return false;
server.addScheduledTask(() -> ControlPanel.applyInventoryAction(player, index));
return true;
```

Vậy `isManagedInventory` xác thực điều gì? Nó lấy **tên của chest đang mở** và so với một danh sách tên menu, trong đó có `W1 AntiCheat`. Nó không kiểm tra rằng chest được tạo bởi `/w1ac`, người chơi có quyền admin, hay packet thuộc một session menu đã được xác thực.

`applyInventoryAction` còn kiểm tra tên hiển thị và loại item được click. Với menu chính, nút `Manage Checks` phải là một **chest item**. Đó vẫn là dữ liệu người chơi tự tạo được: đổi tên một chest thành `W1 AntiCheat` bằng anvil rồi đặt nó xuống; bên trong đặt một chest item được đổi tên thành `Manage Checks`. Mở chest và click item này khiến anti-cheat nhận nó như nút menu thật, sau đó mở giao diện `Manage Checks` do chính mod tạo.

Từ đây đi theo menu:

```text
Manage Checks
  → Speed
  → Punishment Commands
  → Add Punishment Command
```

Nút cuối khiến mod chờ một dòng chat và lưu dòng đó làm punishment cho check `Speed`. Ví dụ, nhập `/tp <tên-của-bạn> W1_player`. Khi Speed check bị kích hoạt, `runPunishments` mở rộng tên người chơi rồi gọi `executeCommand(server, expanded)`: **server** là command sender, nên lệnh không còn chịu quyền của tài khoản thường. Ta được chuyển tới vị trí `W1_player` mà không cần biết tọa độ mansion.

Có một bước thực tế cần lưu ý. Khi violation level đạt ngưỡng, anti-cheat chạy punishment **rồi disconnect** người chơi. Nếu chưa thấy flag trước lúc bị ngắt, hãy kết nối lại ngay khi lượt còn thời gian. Challenge mod giữ session qua logout; sau khi đăng nhập lại ở vị trí đã được teleport, kiểm tra khoảng cách với target và nhận flag. Bản writeup gốc mô tả hướng này, còn thứ tự `runPunishments → disconnect` và khả năng tiếp tục session khi rejoin đều thấy trong code. Tôi chưa có bản ghi một lượt chơi live để khẳng định thời điểm flag hiện trên từng client.

## Kết quả và điểm mấu chốt

Metadata đi kèm ghi flag là `W1{r4nd4r_n3v3r_l13s}`. Cả hai hướng đều nhằm thỏa cùng một điều kiện: tới gần target trong một session đang chạy.

Randar khai thác một dấu vết khó thấy của world generation; anti-cheat khai thác một ranh giới quyền bị đặt sai ở inventory click. Điều khiến hướng thứ hai thú vị là `/w1ac` **đã** có kiểm tra quyền, nhưng đường xử lý packet lại coi tên chest và item do người chơi kiểm soát như bằng chứng của quyền admin. Khóa cửa command không giúp gì nếu một cửa khác dẫn thẳng vào cùng menu.
