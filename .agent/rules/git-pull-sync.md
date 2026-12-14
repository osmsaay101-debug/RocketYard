# Rocket Yard — Co-op Git Pull & DLL Senkron Kuralı

Bu proje 3 kişilik ekip tarafından Steam Co-op (`UnrealEditor-RocketYard.dll` Git LFS senkronlu) olarak geliştirilmektedir.

## `git pull` Yaparken Otomatik Kural
Kullanıcı `git pull` veya `git pull origin main` istediğinde:
1. Önce `Binaries/Win64/*.patch_*` (eski LiveCoding kalıntıları) varsa sil.
2. `git pull origin main` çalıştır.
3. Eğer `git pull` şu hatayı verirse: `The following untracked working tree files would be overwritten by merge: Binaries/Win64/UnrealEditor-RocketYard.dll` (veya `UnrealEditor.modules`):
   - `UnrealEditor` çalışıyorsa kullanıcıya kapatmasını söyle veya çalışmıyorsa doğrudan `Binaries/Win64/UnrealEditor-RocketYard.dll` ve `Binaries/Win64/UnrealEditor.modules` dosyalarını sil.
   - Ardından `git pull origin main` ve `git lfs pull` komutlarını tekrar çalıştır.
4. `git lfs pull` ile `Binaries/Win64/UnrealEditor-RocketYard.dll` dosyasının tam indiğini (pointer metni değil, ~2 MB gerçek DLL olduğunu) doğrula.

## C++ Derleme & Push Kuralı
- `Source/` altında C++ değişikliği yapılıp `Build.bat` ile derlendikten sonra `Binaries/Win64/UnrealEditor-RocketYard.dll` ve `Binaries/Win64/UnrealEditor.modules` dosyalarını da commit'e ekle (`.pdb` dosyaları `.gitignore` ile hariç tutulur).
