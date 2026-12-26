#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "RYAvatarTypes.generated.h"

class USkeletalMesh;
class UTexture2D;

/** G-161: what can be worn. Each slot is a skeletal mesh that follows the body (docs/tasarim/karakter_stili.md) */
UENUM(BlueprintType)
enum class ERYAvatarSlot : uint8
{
	Hair, Brows, Beard, Moustache, Glasses, Hat, Top, Pants, Shoes, Extra,
	/** What a trader has in his hands; nothing a player can choose */
	Held,
	Num UMETA(Hidden)
};

/** G-161: what can be more or less, -1 .. 1 (Bulk, Belly: 0 .. 1). Weight is Thin on the one side and Fat on the other; Height is the size of the whole model;
 *  the others are morph targets with the same name */
UENUM(BlueprintType)
enum class ERYAvatarShape : uint8
{
	Weight, Bulk, Belly, Height,
	HeadSize, HeadWide, Jaw, Cheeks,
	EyeSize, EyeGap, LidTop, LidTilt,
	BrowUp, BrowTilt, BrowThick,
	NoseSize, NoseWide, NoseLong, NoseHook, NoseUp,
	MouthWide, MouthCurve, LipThick,
	EarSize, EarOut,
	/** G-167: a crooked grin, one raised eyebrow, the lower lids */
	MouthSide, BrowOne, LidLow,
	Num UMETA(Hidden)
};

/** G-167: what a face shows for a while on top of its own shape (UCOMP_Avatar) */
UENUM(BlueprintType)
enum class ERYAvatarMood : uint8
{
	Calm, Smile, Laugh, Shock, Angry,
	/** Lifting, pushing: clenched teeth */
	Strain,
	/** Knocked down */
	Dizzy,
	Sleep,
	/** Lips round a cigarette or a glass */
	Puff,
	Num UMETA(Hidden)
};

/** G-161: every colour that can be chosen. The second colour of a part is its TintB */
UENUM(BlueprintType)
enum class ERYAvatarColor : uint8
{
	Skin, Eyes, Hair, Brows, Beard, Moustache,
	Glasses, Glasses2, Hat, Hat2, Top, Top2, Pants, Pants2, Shoes, Shoes2, Extra, Extra2,
	Num UMETA(Hidden)
};

/** G-161: marks on the skin, 0 .. 1 */
UENUM(BlueprintType)
enum class ERYAvatarMark : uint8
{
	Stubble, Scar, Freckles,
	Num UMETA(Hidden)
};

UENUM(BlueprintType)
enum class ERYAvatarPalette : uint8 { Skin, Eyes, Hair, Cloth };

/**
 * G-161: how somebody looks, in 63 bytes: codes into DT_AvatarParts and DT_AvatarColors and small numbers. Travels over the network and lies in the player's
 * settings, so codes never change their meaning. Not set (bSet false): the one who dresses him picks a preset.
 */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYAvatar
{
	GENERATED_BODY()

	static constexpr int32 NumSlots = static_cast<int32>(ERYAvatarSlot::Num);
	static constexpr int32 NumShapes = static_cast<int32>(ERYAvatarShape::Num);
	static constexpr int32 NumColors = static_cast<int32>(ERYAvatarColor::Num);
	static constexpr int32 NumMarks = static_cast<int32>(ERYAvatarMark::Num);

	bool bSet = false;
	/** Code of the row in DT_AvatarParts; 0 = nothing there */
	uint8 Parts[NumSlots] = {};
	/** -100 .. 100 */
	int8 Shapes[NumShapes] = {};
	/** Code of the row in DT_AvatarColors; 0 = the colour the part was made with */
	uint8 Colors[NumColors] = {};
	/** 0 .. 100 */
	uint8 Marks[NumMarks] = {};

	uint8& Part(ERYAvatarSlot Slot) { return Parts[static_cast<int32>(Slot)]; }
	uint8 Part(ERYAvatarSlot Slot) const { return Parts[static_cast<int32>(Slot)]; }
	uint8& Color(ERYAvatarColor Which) { return Colors[static_cast<int32>(Which)]; }
	uint8 Color(ERYAvatarColor Which) const { return Colors[static_cast<int32>(Which)]; }
	float Shape(ERYAvatarShape Which) const { return Shapes[static_cast<int32>(Which)] / 100.f; }
	void SetShape(ERYAvatarShape Which, float Value) { Shapes[static_cast<int32>(Which)] = static_cast<int8>(FMath::RoundToInt(FMath::Clamp(Value, MinOf(Which), 1.f) * 100.f)); }
	float Mark(ERYAvatarMark Which) const { return Marks[static_cast<int32>(Which)] / 100.f; }
	void SetMark(ERYAvatarMark Which, float Value) { Marks[static_cast<int32>(Which)] = static_cast<uint8>(FMath::RoundToInt(FMath::Clamp(Value, 0.f, 1.f) * 100.f)); }

	/** The lowest value of a shape: the burly and the pot-bellied have no opposite */
	static float MinOf(ERYAvatarShape Which) { return Which == ERYAvatarShape::Bulk || Which == ERYAvatarShape::Belly ? 0.f : -1.f; }

	/** The main and the second colour of a slot (Num: it has none) */
	static ERYAvatarColor ColorOf(ERYAvatarSlot Slot, bool bSecond = false);
	static ERYAvatarPalette PaletteOf(ERYAvatarColor Which);

	void Serialize(FArchive& Ar);
	bool NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess);
	bool operator==(const FRYAvatar& Other) const;
	bool operator!=(const FRYAvatar& Other) const { return !(*this == Other); }

	/** One line for the settings file; FromText leaves the avatar unset when the line is not one */
	FString ToText() const;
	static FRYAvatar FromText(const FString& Text);
};

template<>
struct TStructOpsTypeTraits<FRYAvatar> : public TStructOpsTypeTraitsBase2<FRYAvatar>
{
	enum { WithNetSerializer = true, WithIdenticalViaEquality = true, WithCopy = true }; // the arrays are no UPROPERTYs: without WithCopy the engine would copy nothing
};

/** G-161: one row of DT_AvatarParts. Written by Tools/UE5/import_avatar_g161.py */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYAvatarPartRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	ERYAvatarSlot Slot = ERYAvatarSlot::Hair;

	/** 1 .. 255, its own within the slot and for ever: saved looks and other players know it by this number */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	uint8 Code = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TSoftObjectPtr<USkeletalMesh> Mesh;

	/** Its picture on the tiles of the character editor */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TSoftObjectPtr<UTexture2D> Icon;

	/** The sleeves the owner sees on his own arms */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TSoftObjectPtr<USkeletalMesh> OwnSleeves;

	/** Tops: the sleeves reach past the elbows. The drawn arms of the arm wrestling table wear one then, else they are bare */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	bool bLongSleeves = false;

	/** Guards' uniforms and the traders' own clothes: a player who asks for them does not get them */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	bool bNpcOnly = false;

	/** A hat that swallows the hair */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	bool bHidesHair = false;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	bool bCastShadow = true;

	/** How many of its tints a player can choose (0 .. 2), and the colours it was made with */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	int32 NumTints = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TArray<FLinearColor> Tints;

	/** Tops: the prisoner's white number card, in the body's rest pose: its middle, the way it faces, its up */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	bool bCard = false;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	FVector CardAt = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	FVector CardNormal = FVector::RightVector;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	FVector CardUp = FVector::UpVector;

	/** How far Fat, Thin, Bulk and Belly move the card's middle, a point 3 cm above it and one 3 cm beside it (4 x 3) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TArray<FVector> CardMoves;

	/** Hats, and hair without a hat: where the headlamp's strap goes round them, against its place on the bare head (rest pose, cm), and its size */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	FVector HeadlampShift = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	float HeadlampScale = 1.f;

	/** Hats: how flat they press the hair (0 .. 1) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	float UnderHat = 1.f;

	/** Thick tops: how far a chain, scarf or towel is lifted off them (0 .. 1) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	float OverCoat = 0.f;

	/** Tops with sleeves down to the wrist: how much thinner the arm inside them gets (0 .. 1) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	float UnderSleeve = 0.f;
};

/** G-161: one row of DT_AvatarColors */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYAvatarColorRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	ERYAvatarPalette Palette = ERYAvatarPalette::Cloth;

	/** 1 .. 255, its own within the palette and for ever */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	uint8 Code = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	FLinearColor Color = FLinearColor::White;
};

/** G-161: one row of DT_AvatarPresets: somebody ready-made. Prisoner_1.. for players without a look of their own, Guard_1.., Trader_<Name>; Pick_1.. are offered in the editor */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYAvatarPresetRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	FText DisplayName;

	/** Row names of DT_AvatarParts */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TArray<FName> Parts;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TMap<ERYAvatarShape, float> Shapes;

	/** Row names of DT_AvatarColors */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TMap<ERYAvatarColor, FName> Colors;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Avatar")
	TMap<ERYAvatarMark, float> Marks;
};

/** G-161: the three tables, and everything that has to be asked of them. Game thread. */
struct ROCKETYARD_API FRYAvatarTables
{
	static const UDataTable* Parts();
	static const UDataTable* Colors();
	static const UDataTable* Presets();

	/** The part with this code; null: 0, or there is none */
	static const FRYAvatarPartRow* Part(ERYAvatarSlot Slot, uint8 Code);
	static const FRYAvatarColorRow* Color(ERYAvatarPalette Palette, uint8 Code);

	/** Everything a player can choose in a slot / a palette, in the order of the codes */
	static TArray<const FRYAvatarPartRow*> PartsOf(ERYAvatarSlot Slot, bool bForPlayers = true);
	static TArray<const FRYAvatarColorRow*> ColorsOf(ERYAvatarPalette Palette);

	/** Prisoner_1.. / Pick_1..: rows with this prefix, in order */
	static TArray<FName> PresetsOf(const TCHAR* Prefix);
	static FRYAvatar Preset(FName Row);
	static FRYAvatar FromRow(const FRYAvatarPresetRow& Row);

	/** A look put together by chance out of what players can choose; it always wears top, trousers and shoes */
	static FRYAvatar Random(FRandomStream& Dice);

	/** Server and settings file: brings a look from outside into order. Unknown or forbidden parts go (top, trousers, shoes and brows get the first allowed one),
	 *  unknown colours become the part's own, numbers stay in range. */
	static FRYAvatar Clean(const FRYAvatar& From);

	/** The look this player has made on this machine (user settings); not set: none yet */
	static FRYAvatar LoadOwn();
	static void SaveOwn(const FRYAvatar& Look);
};
