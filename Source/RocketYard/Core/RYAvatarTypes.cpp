#include "Core/RYAvatarTypes.h"

#include "Misc/ConfigCacheIni.h"
#include "Misc/PackageName.h"
#include "Serialization/MemoryReader.h"
#include "Serialization/MemoryWriter.h"

namespace RYAvatarLocal
{
	/** 2: G-167's shapes behind the 25 of format 1 */
	constexpr uint8 Format = 2;
	constexpr int32 ShapesOfFormat1 = 25;

	/** The table, found once; none yet (a fresh checkout before the import): null and no warning */
	const UDataTable* Table(const TCHAR* Name, TWeakObjectPtr<UDataTable>& Kept)
	{
		if (!Kept.IsValid())
		{
			const FString Package = FString(TEXT("/Game/Data/")) + Name;
			UDataTable* Found = FPackageName::DoesPackageExist(Package) ? LoadObject<UDataTable>(nullptr, *(Package + TEXT(".") + Name)) : nullptr;
			if (Found)
			{
				Found->AddToRoot(); // three small tables, asked for all the time
			}
			Kept = Found;
		}
		return Kept.Get();
	}

	bool NeedsOne(ERYAvatarSlot Slot)
	{
		return Slot == ERYAvatarSlot::Top || Slot == ERYAvatarSlot::Pants || Slot == ERYAvatarSlot::Shoes;
	}
}

using namespace RYAvatarLocal;

ERYAvatarColor FRYAvatar::ColorOf(ERYAvatarSlot Slot, bool bSecond)
{
	switch (Slot)
	{
	case ERYAvatarSlot::Hair:      return bSecond ? ERYAvatarColor::Num : ERYAvatarColor::Hair;
	case ERYAvatarSlot::Brows:     return bSecond ? ERYAvatarColor::Num : ERYAvatarColor::Brows;
	case ERYAvatarSlot::Beard:     return bSecond ? ERYAvatarColor::Num : ERYAvatarColor::Beard;
	case ERYAvatarSlot::Moustache: return bSecond ? ERYAvatarColor::Num : ERYAvatarColor::Moustache;
	case ERYAvatarSlot::Glasses:   return bSecond ? ERYAvatarColor::Glasses2 : ERYAvatarColor::Glasses;
	case ERYAvatarSlot::Hat:       return bSecond ? ERYAvatarColor::Hat2 : ERYAvatarColor::Hat;
	case ERYAvatarSlot::Top:       return bSecond ? ERYAvatarColor::Top2 : ERYAvatarColor::Top;
	case ERYAvatarSlot::Pants:     return bSecond ? ERYAvatarColor::Pants2 : ERYAvatarColor::Pants;
	case ERYAvatarSlot::Shoes:     return bSecond ? ERYAvatarColor::Shoes2 : ERYAvatarColor::Shoes;
	case ERYAvatarSlot::Extra:     return bSecond ? ERYAvatarColor::Extra2 : ERYAvatarColor::Extra;
	default:                       return ERYAvatarColor::Num;
	}
}

ERYAvatarPalette FRYAvatar::PaletteOf(ERYAvatarColor Which)
{
	switch (Which)
	{
	case ERYAvatarColor::Skin:      return ERYAvatarPalette::Skin;
	case ERYAvatarColor::Eyes:      return ERYAvatarPalette::Eyes;
	case ERYAvatarColor::Hair:
	case ERYAvatarColor::Brows:
	case ERYAvatarColor::Beard:
	case ERYAvatarColor::Moustache: return ERYAvatarPalette::Hair;
	default:                        return ERYAvatarPalette::Cloth;
	}
}

void FRYAvatar::Serialize(FArchive& Ar)
{
	uint8 Set = bSet ? 1 : 0;
	Ar << Set;
	bSet = Set != 0;
	if (!bSet)
	{
		if (Ar.IsLoading())
		{
			*this = FRYAvatar();
		}
		return;
	}
	Ar.Serialize(Parts, sizeof(Parts));
	Ar.Serialize(Shapes, sizeof(Shapes));
	Ar.Serialize(Colors, sizeof(Colors));
	Ar.Serialize(Marks, sizeof(Marks));
}

bool FRYAvatar::NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess)
{
	Serialize(Ar);
	bOutSuccess = !Ar.IsError();
	return true;
}

bool FRYAvatar::operator==(const FRYAvatar& Other) const
{
	return bSet == Other.bSet && FMemory::Memcmp(Parts, Other.Parts, sizeof(Parts)) == 0 && FMemory::Memcmp(Shapes, Other.Shapes, sizeof(Shapes)) == 0
		&& FMemory::Memcmp(Colors, Other.Colors, sizeof(Colors)) == 0 && FMemory::Memcmp(Marks, Other.Marks, sizeof(Marks)) == 0;
}

FString FRYAvatar::ToText() const
{
	TArray<uint8> Bytes;
	FMemoryWriter Ar(Bytes);
	uint8 Version = Format;
	Ar << Version;
	const_cast<FRYAvatar*>(this)->Serialize(Ar);
	return BytesToHex(Bytes.GetData(), Bytes.Num());
}

FRYAvatar FRYAvatar::FromText(const FString& Text)
{
	constexpr int32 Size = 2 + NumSlots + NumShapes + NumColors + NumMarks, Newer = NumShapes - ShapesOfFormat1;
	FRYAvatar Out;
	for (const TCHAR C : Text)
	{
		if (!FChar::IsHexDigit(C))
		{
			return Out;
		}
	}
	if (Text.Len() != Size * 2 && Text.Len() != (Size - Newer) * 2)
	{
		return Out;
	}
	TArray<uint8> Bytes;
	Bytes.SetNumZeroed(Text.Len() / 2);
	HexToBytes(Text, Bytes.GetData());
	if (Bytes[0] == 1 && Bytes.Num() == Size - Newer)
	{
		// a look from before G-167: the new face has its crooked grin and its raised eyebrow
		Bytes.InsertZeroed(2 + NumSlots + ShapesOfFormat1, Newer);
		Bytes[2 + NumSlots + static_cast<int32>(ERYAvatarShape::MouthSide)] = Bytes[2 + NumSlots + static_cast<int32>(ERYAvatarShape::BrowOne)] = 100;
		Bytes[0] = Format;
	}
	if (Bytes.Num() != Size)
	{
		return Out;
	}
	FMemoryReader Ar(Bytes);
	uint8 Version = 0;
	Ar << Version;
	if (Version == Format)
	{
		Out.Serialize(Ar);
	}
	return Out;
}

const UDataTable* FRYAvatarTables::Parts()
{
	static TWeakObjectPtr<UDataTable> Kept;
	return Table(TEXT("DT_AvatarParts"), Kept);
}

const UDataTable* FRYAvatarTables::Colors()
{
	static TWeakObjectPtr<UDataTable> Kept;
	return Table(TEXT("DT_AvatarColors"), Kept);
}

const UDataTable* FRYAvatarTables::Presets()
{
	static TWeakObjectPtr<UDataTable> Kept;
	return Table(TEXT("DT_AvatarPresets"), Kept);
}

const FRYAvatarPartRow* FRYAvatarTables::Part(ERYAvatarSlot Slot, uint8 Code)
{
	const UDataTable* Table = Code ? Parts() : nullptr;
	if (Table)
	{
		for (const TPair<FName, uint8*>& Row : Table->GetRowMap())
		{
			const FRYAvatarPartRow* It = reinterpret_cast<const FRYAvatarPartRow*>(Row.Value);
			if (It->Slot == Slot && It->Code == Code)
			{
				return It;
			}
		}
	}
	return nullptr;
}

const FRYAvatarColorRow* FRYAvatarTables::Color(ERYAvatarPalette Palette, uint8 Code)
{
	const UDataTable* Table = Code ? Colors() : nullptr;
	if (Table)
	{
		for (const TPair<FName, uint8*>& Row : Table->GetRowMap())
		{
			const FRYAvatarColorRow* It = reinterpret_cast<const FRYAvatarColorRow*>(Row.Value);
			if (It->Palette == Palette && It->Code == Code)
			{
				return It;
			}
		}
	}
	return nullptr;
}

TArray<const FRYAvatarPartRow*> FRYAvatarTables::PartsOf(ERYAvatarSlot Slot, bool bForPlayers)
{
	TArray<const FRYAvatarPartRow*> Out;
	if (const UDataTable* Table = Parts())
	{
		for (const TPair<FName, uint8*>& Row : Table->GetRowMap())
		{
			const FRYAvatarPartRow* It = reinterpret_cast<const FRYAvatarPartRow*>(Row.Value);
			if (It->Slot == Slot && It->Code && !(bForPlayers && It->bNpcOnly))
			{
				Out.Add(It);
			}
		}
	}
	Out.Sort([](const FRYAvatarPartRow& A, const FRYAvatarPartRow& B) { return A.Code < B.Code; });
	return Out;
}

TArray<const FRYAvatarColorRow*> FRYAvatarTables::ColorsOf(ERYAvatarPalette Palette)
{
	TArray<const FRYAvatarColorRow*> Out;
	if (const UDataTable* Table = Colors())
	{
		for (const TPair<FName, uint8*>& Row : Table->GetRowMap())
		{
			const FRYAvatarColorRow* It = reinterpret_cast<const FRYAvatarColorRow*>(Row.Value);
			if (It->Palette == Palette && It->Code)
			{
				Out.Add(It);
			}
		}
	}
	Out.Sort([](const FRYAvatarColorRow& A, const FRYAvatarColorRow& B) { return A.Code < B.Code; });
	return Out;
}

TArray<FName> FRYAvatarTables::PresetsOf(const TCHAR* Prefix)
{
	TArray<FName> Out;
	if (const UDataTable* Table = Presets())
	{
		for (int32 i = 1;; ++i)
		{
			const FName Row(*FString::Printf(TEXT("%s_%d"), Prefix, i));
			if (!Table->GetRowMap().Contains(Row))
			{
				break;
			}
			Out.Add(Row);
		}
	}
	return Out;
}

FRYAvatar FRYAvatarTables::Preset(FName Row)
{
	const UDataTable* Table = Presets();
	const FRYAvatarPresetRow* From = Table && Table->GetRowMap().Contains(Row) ? Table->FindRow<FRYAvatarPresetRow>(Row, TEXT("Avatar"), false) : nullptr;
	return From ? FromRow(*From) : FRYAvatar();
}

FRYAvatar FRYAvatarTables::FromRow(const FRYAvatarPresetRow& Row)
{
	FRYAvatar Out;
	Out.bSet = true;
	for (const FName Name : Row.Parts)
	{
		if (const FRYAvatarPartRow* Part = Parts() ? Parts()->FindRow<FRYAvatarPartRow>(Name, TEXT("Avatar preset"), false) : nullptr)
		{
			Out.Part(Part->Slot) = Part->Code;
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("Avatar preset %s: no part %s"), *Row.DisplayName.ToString(), *Name.ToString());
		}
	}
	for (const TPair<ERYAvatarShape, float>& It : Row.Shapes)
	{
		Out.SetShape(It.Key, It.Value);
	}
	for (const TPair<ERYAvatarColor, FName>& It : Row.Colors)
	{
		if (const FRYAvatarColorRow* Color = Colors() ? Colors()->FindRow<FRYAvatarColorRow>(It.Value, TEXT("Avatar preset"), false) : nullptr)
		{
			Out.Color(It.Key) = Color->Code;
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("Avatar preset %s: no colour %s"), *Row.DisplayName.ToString(), *It.Value.ToString());
		}
	}
	for (const TPair<ERYAvatarMark, float>& It : Row.Marks)
	{
		Out.SetMark(It.Key, It.Value);
	}
	return Out;
}

FRYAvatar FRYAvatarTables::Random(FRandomStream& Dice)
{
	FRYAvatar Out;
	Out.bSet = true;
	/** How often a slot stays empty */
	static constexpr float Empty[FRYAvatar::NumSlots] = { .12f, .02f, .55f, .60f, .65f, .50f, 0.f, 0.f, 0.f, .75f, 1.f };
	for (int32 i = 0; i < FRYAvatar::NumSlots; ++i)
	{
		const TArray<const FRYAvatarPartRow*> All = PartsOf(static_cast<ERYAvatarSlot>(i));
		if (All.Num() > 0 && Dice.FRand() >= Empty[i])
		{
			Out.Parts[i] = All[Dice.RandHelper(All.Num())]->Code;
		}
	}
	for (int32 i = 0; i < FRYAvatar::NumShapes; ++i)
	{
		const ERYAvatarShape Which = static_cast<ERYAvatarShape>(i);
		const float Side = Dice.FRandRange(-1.f, 1.f);
		const float Value = Side * FMath::Abs(Side) * .85f; // mostly small, sometimes a lot
		Out.SetShape(Which, FRYAvatar::MinOf(Which) < 0.f ? Value : FMath::Max(0.f, Value));
	}
	Out.SetShape(ERYAvatarShape::Weight, Dice.FRandRange(-1.f, 1.f));
	for (int32 i = 0; i < FRYAvatar::NumColors; ++i)
	{
		const TArray<const FRYAvatarColorRow*> All = ColorsOf(FRYAvatar::PaletteOf(static_cast<ERYAvatarColor>(i)));
		const bool bCloth = FRYAvatar::PaletteOf(static_cast<ERYAvatarColor>(i)) == ERYAvatarPalette::Cloth;
		Out.Colors[i] = All.Num() > 0 && !(bCloth && Dice.FRand() < .5f) ? All[Dice.RandHelper(All.Num())]->Code : 0;
	}
	Out.Color(ERYAvatarColor::Brows) = Out.Color(ERYAvatarColor::Beard) = Out.Color(ERYAvatarColor::Moustache) = Out.Color(ERYAvatarColor::Hair);
	Out.SetMark(ERYAvatarMark::Stubble, Dice.FRand() < .5f ? Dice.FRand() : 0.f);
	Out.SetMark(ERYAvatarMark::Scar, Dice.FRand() < .15f ? 1.f : 0.f);
	Out.SetMark(ERYAvatarMark::Freckles, Dice.FRand() < .25f ? Dice.FRand() : 0.f);
	return Out;
}

FRYAvatar FRYAvatarTables::Clean(const FRYAvatar& From)
{
	if (!From.bSet)
	{
		return FRYAvatar();
	}
	FRYAvatar Out = From;
	for (int32 i = 0; i < FRYAvatar::NumSlots; ++i)
	{
		const ERYAvatarSlot Slot = static_cast<ERYAvatarSlot>(i);
		const FRYAvatarPartRow* Row = Part(Slot, Out.Parts[i]);
		if (!Row || Row->bNpcOnly)
		{
			const TArray<const FRYAvatarPartRow*> All = NeedsOne(Slot) ? PartsOf(Slot) : TArray<const FRYAvatarPartRow*>();
			Out.Parts[i] = All.Num() > 0 ? All[0]->Code : 0;
		}
	}
	for (int32 i = 0; i < FRYAvatar::NumShapes; ++i)
	{
		const ERYAvatarShape Which = static_cast<ERYAvatarShape>(i);
		Out.SetShape(Which, Out.Shape(Which));
	}
	for (int32 i = 0; i < FRYAvatar::NumColors; ++i)
	{
		if (!Color(FRYAvatar::PaletteOf(static_cast<ERYAvatarColor>(i)), Out.Colors[i]))
		{
			Out.Colors[i] = 0;
		}
	}
	for (int32 i = 0; i < FRYAvatar::NumMarks; ++i)
	{
		Out.SetMark(static_cast<ERYAvatarMark>(i), Out.Mark(static_cast<ERYAvatarMark>(i)));
	}
	return Out;
}

FRYAvatar FRYAvatarTables::LoadOwn()
{
	FString Text;
	if (GConfig)
	{
		GConfig->GetString(TEXT("/Script/RocketYard.Settings"), TEXT("Avatar"), Text, GGameUserSettingsIni);
	}
	return Clean(FRYAvatar::FromText(Text));
}

void FRYAvatarTables::SaveOwn(const FRYAvatar& Look)
{
	if (GConfig)
	{
		GConfig->SetString(TEXT("/Script/RocketYard.Settings"), TEXT("Avatar"), *Look.ToText(), GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
}
