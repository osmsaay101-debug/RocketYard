// Rocket Yard - G-168: what lies on the roulette table and hangs beside its wheel. Everything here is drawn from what the server replicates, so whoever
// comes later or only stands by sees the same.
#include "Activities/RouletteTable.h"

#include "Activities/CasinoRules.h"
#include "Activities/RouletteLayout.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "MeshVertexPainter/MeshVertexPainter.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileFX.h"

namespace RYRouletteLook
{
	const FLinearColor& PaintOf(int32 Paint)
	{
		// They have to be told apart on green, red and black
		static const FLinearColor Paints[ARouletteTable::NumPaints] = {
			FLinearColor::FromSRGBColor(FColor(0xF2, 0xC2, 0x1A)), // yellow
			FLinearColor::FromSRGBColor(FColor(0x2F, 0x7B, 0xFF)), // blue
			FLinearColor::FromSRGBColor(FColor(0xF0, 0x7A, 0x1A)), // orange
			FLinearColor::FromSRGBColor(FColor(0x8E, 0x3F, 0xD6)), // violet
			FLinearColor::FromSRGBColor(FColor(0x17, 0xC3, 0xB2)), // turquoise
			FLinearColor::FromSRGBColor(FColor(0xFF, 0x6F, 0xB0)), // pink
			FLinearColor::FromSRGBColor(FColor(0xF3, 0xEA, 0xD6)), // cream
			FLinearColor::FromSRGBColor(FColor(0x7B, 0x4A, 0x2A))  // brown
		};
		return Paints[FMath::Clamp(Paint, 0, ARouletteTable::NumPaints - 1)];
	}

	const FLinearColor Brass(0.62f, 0.36f, 0.09f), Gold(0.97f, 0.55f, 0.09f), Mahogany(0.11f, 0.028f, 0.012f), Baize(0.008f, 0.075f, 0.028f);

	FLinearColor PocketPaint(int32 Number)
	{
		return Number == 0 ? FLinearColor(0.012f, 0.17f, 0.045f) : RYCasino::IsRed(Number) ? FLinearColor(0.42f, 0.014f, 0.012f) : FLinearColor(0.012f, 0.012f, 0.014f);
	}

	// Chips: so many lie on each other before the croupier changes them for bigger ones, and how the last ones fall
	constexpr int32 Tallest = 10, TallestPay = 20;
	constexpr double DropTime = 0.16, DropStep = 0.04;
	constexpr float DropHeight = 6.f;

	double DropEnd(int32 Nth) { return DropTime + DropStep * FMath::Min(Nth, 8); }

	/** Where the pile of one of several players stands on a field they share */
	FVector2D Beside(int32 Num, int32 Nth)
	{
		static const FVector2D Four[4] = { FVector2D(-2.1, -2.1), FVector2D(2.1, 2.1), FVector2D(2.1, -2.1), FVector2D(-2.1, 2.1) };
		const double Way = Nth * UE_DOUBLE_PI / 4.0;
		return Num <= 1 ? FVector2D::ZeroVector : Num <= 4 ? Four[Nth & 3] : FVector2D(FMath::Cos(Way), FMath::Sin(Way)) * 4.6;
	}

	// The board stands on the padded rim behind the wheel, between two brass posts; it leans back a little and looks at the players.
	// In its own space X is out of the wood, Y to the reader's left
	const FVector BoardPlace(83.f, -58.5f, 110.f);
	constexpr float BoardLean = 25.f, BoardLong = 68.f, BoardHigh = 24.f, BoardThick = 2.f;
	constexpr float RimTop = 96.5f, PostTop = 113.f, PostOut = 36.f;
	constexpr float TagScale = 2.5f, TagPitch = 10.9f, TagRow = 5.5f, TagFace = 3.7f;
	constexpr int32 TagsInRow = ARouletteTable::NumTags / 2;
	constexpr double SlideTime = 0.55;
	const FRotator FaceOut(-90.f, 0.f, 0.f), Lengthwise(0.f, 0.f, 90.f);

	FTransform Board() { return FTransform(FRotator(BoardLean, 90.f, 0.f), BoardPlace); }

	FVector TagAt(int32 i)
	{
		return FVector(0.5f * BoardThick, TagPitch * (0.5f * (TagsInRow - 1) - i % TagsInRow), i < TagsInRow ? TagRow : -TagRow);
	}

	/** The size of the engine's cylinder (100 cm high and wide) */
	FVector Disc(float Radius, float High) { return FVector(Radius * 0.02f, Radius * 0.02f, High * 0.01f); }
}

ARouletteTable::ARouletteTable()
{
	PlayRange = 450.f;
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(166.f, 0.f, 56.f), FVector(143.f, 68.f, 54.f));
	Rotor = AddPart(TEXT("Rotor"), TEXT("SM_Casino_RouletteRotor"), RYRoulette::WheelPlace);
	Ball = AddPart(TEXT("Ball"), TEXT("SM_Casino_Ball"), RYRoulette::WheelPlace);
	Ball->SetCullDistance(1200.f);
	Ball->SetVisibility(false);
	Dolly = AddPart(TEXT("Dolly"), TEXT("SM_Casino_Dolly"), RYRoulette::WheelPlace);
	Dolly->SetCullDistance(1200.f);
	Dolly->SetVisibility(false);
	RollSound = CasinoSound(TEXT("SFX_Casino_BallRoll"));
	DropSound = CasinoSound(TEXT("SFX_Casino_BallDrop"));

	// G-168: every instance has its own colour (Tools/UE5/roulette_look_g168.py makes the material)
	UMaterialInterface* Tint = LoadCasinoAsset<UMaterialInterface>(TEXT("/Game/Art/Ships/Casino/M_Casino_Tint.M_Casino_Tint"));
	const auto Dress = [Tint](UInstancedStaticMeshComponent* Mesh)
	{
		Mesh->SetNumCustomDataFloats(NumLook);
		if (Tint)
		{
			Mesh->SetMaterial(0, Tint);
		}
	};
	for (UInstancedStaticMeshComponent* Chips : ChipMeshes)
	{
		Dress(Chips);
	}
	const auto AddMany = [this, &Dress](const TCHAR* Name, const TCHAR* Path)
	{
		UInstancedStaticMeshComponent* Mesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		Mesh->SetupAttachment(RootComponent);
		Mesh->SetStaticMesh(LoadCasinoAsset<UStaticMesh>(Path));
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->SetCullDistances(1500, 2000);
		Mesh->SetCastShadow(false);
		Mesh->bDisableCollision = true;
		Dress(Mesh);
		return Mesh;
	};
	TagMesh = AddMany(TEXT("BoardTags"), TEXT("/Game/Art/Ships/Casino/SM_Casino_Chip_10.SM_Casino_Chip_10"));
	RoundMesh = AddMany(TEXT("Rounds"), TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	BarMesh = AddMany(TEXT("Frames"), TEXT("/Engine/BasicShapes/Cube.Cube"));

	BoardWood = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BoardWood"));
	BoardWood->SetupAttachment(RootComponent);
	BoardWood->SetStaticMesh(LoadCasinoAsset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cube.Cube")));
	BoardWood->SetMaterial(0, LoadCasinoAsset<UMaterialInterface>(TEXT("/Game/Art/Ships/G50/MI_Ship_Varnish.MI_Ship_Varnish")));
	BoardWood->SetRelativeTransform(FTransform(FQuat::Identity, FVector::ZeroVector, FVector(RYRouletteLook::BoardThick, RYRouletteLook::BoardLong, RYRouletteLook::BoardHigh) * 0.01) * RYRouletteLook::Board());
	BoardWood->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BoardWood->SetCanEverAffectNavigation(false);
	BoardWood->SetCullDistance(3000.f);
	for (const float Side : { -1.f, 1.f })
	{
		BoardKnobs.Add(AddPart(Side < 0.f ? TEXT("BoardKnob0") : TEXT("BoardKnob1"), TEXT("SM_Casino_Dolly"),
			FVector(RYRouletteLook::BoardPlace.X + Side * RYRouletteLook::PostOut, RYRouletteLook::BoardPlace.Y, RYRouletteLook::PostTop)));
	}
	for (int32 i = 0; i < NumTags; ++i)
	{
		UTextRenderComponent* Text = CreateDefaultSubobject<UTextRenderComponent>(*FString::Printf(TEXT("TagText%d"), i));
		Text->SetupAttachment(RootComponent);
		Text->SetHorizontalAlignment(EHTA_Center);
		Text->SetVerticalAlignment(EVRTA_TextCenter);
		Text->SetWorldSize(6.f);
		Text->SetTextRenderColor(FColor(245, 234, 210));
		Text->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Text->SetCastShadow(false);
		Text->SetCullDistance(1500.f);
		Text->SetVisibility(false);
		TagTexts.Add(Text);
	}
}

void ARouletteTable::BeginPlay()
{
	Super::BeginPlay();
	SeenRound = Shown.Round;
	SeenPhase = Shown.Phase;
	SoundStep = Shown.Phase == ERoulettePhase::Result ? 4 : 0;
	if (GetNetMode() != NM_DedicatedServer && BoardWood->GetStaticMesh())
	{
		// The ship's materials take their colour from the vertices, and the engine's cube has none
		FMeshVertexPainter::PaintVerticesSingleColor(BoardWood, RYRouletteLook::Mahogany, false);
	}
	NoteChips(true);
	WakeUp();
}

// ------------------------------------------------------------------------------------------------------------- instances

void ARouletteTable::FDrawn::Add(const FTransform& Where, const FLinearColor& Paint, float Glow, float Metal)
{
	At.Add(Where);
	Look.Append({ Paint.R, Paint.G, Paint.B, Glow, Metal });
}

void ARouletteTable::FDrawn::Show(UInstancedStaticMeshComponent* Mesh)
{
	bool bSame = At.Num() == ShownAt.Num() && Look == ShownLook;
	for (int32 i = 0; bSame && i < At.Num(); ++i)
	{
		bSame = At[i].Equals(ShownAt[i], 0.001);
	}
	if (!bSame && Mesh)
	{
		if (Mesh->GetInstanceCount() == At.Num())
		{
			Mesh->BatchUpdateInstancesTransforms(0, At, false, true, true);
		}
		else
		{
			Mesh->ClearInstances();
			Mesh->AddInstances(At, false);
		}
		if (At.Num() > 0)
		{
			Mesh->SetCustomData(0, At.Num() - 1, Look, true);
		}
		Swap(At, ShownAt);
		Swap(Look, ShownLook);
	}
	At.Reset();
	Look.Reset();
}

// ----------------------------------------------------------------------------------------------------------- the cloth

void ARouletteTable::DrawChip(int32 Value, const FVector& At, float Turn, const FLinearColor& Paint, float Glow)
{
	static const int32 Worth[NumChipKinds] = { 100, 50, 25, 10, 5 };
	int32 Kind = 0;
	while (Kind < NumChipKinds - 1 && Worth[Kind] > Value)
	{
		++Kind;
	}
	ChipsDrawn[Kind].Add(FTransform(FRotator(0.f, Turn, 0.f), At), Paint, Glow);
}

int32 ARouletteTable::DrawAmount(int32 Amount, const FVector& At, const FLinearColor& Paint, int32 MaxHigh)
{
	static const int32 Worth[NumChipKinds] = { 100, 50, 25, 10, 5 };
	FRandomStream Mess(Amount * 7 + 3);
	int32 Num = 0;
	for (int32 Kind = 0; Kind < NumChipKinds; ++Kind)
	{
		for (; Amount >= Worth[Kind] && Num < 4 * MaxHigh; Amount -= Worth[Kind], ++Num)
		{
			// What is too much for one pile stands beside it
			const FVector Shift(4.2f * (Num / MaxHigh) + Mess.FRandRange(-0.12f, 0.12f), Mess.FRandRange(-0.12f, 0.12f), (Num % MaxHigh) * ChipHeight);
			DrawChip(Worth[Kind], At + Shift, Mess.FRandRange(0.f, 360.f), Paint);
		}
	}
	return Num;
}

float ARouletteTable::DrawPile(const FRoulettePlayer& Whose, const FRYRoulettePile& Pile, const FVector& At)
{
	const TArray<int32>& Values = Rules().RouletteChips;
	const FLinearColor& Paint = RYRouletteLook::PaintOf(Whose.Paint);
	const FSeenPile* Seen = SeenPiles.FindByPredicate([&](const FSeenPile& S) { return S.Paint == Whose.Paint && S.Field == Pile.Field; });
	const double Since = Seen ? GetWorld()->GetTimeSeconds() - Seen->At : 10.0;
	const int32 Num = Pile.Chips.Num(), Old = Seen ? FMath::Min(Seen->Old, Num) : Num;
	const auto ValueOf = [&](int32 i) { return Values.IsValidIndex(Pile.Chips[i]) ? Values[Pile.Chips[i]] : 0; };

	int32 First = 0, High = 0;
	if (Num > RYRouletteLook::Tallest)
	{
		// Too high to look over: the croupier has changed what lies there for bigger chips; what is still falling comes on top
		int32 Lies = 0;
		for (; First < Num && (First < Old || Since >= RYRouletteLook::DropEnd(First - Old)); ++First)
		{
			Lies += ValueOf(First);
		}
		High = DrawAmount(Lies, At, Paint, RYRouletteLook::TallestPay);
	}
	FRandomStream Mess(Whose.Paint * 977 + Pile.Field * 31 + 5);
	for (int32 i = 0; i < Num; ++i)
	{
		const FVector Shift(Mess.FRandRange(-0.14f, 0.14f), Mess.FRandRange(-0.14f, 0.14f), 0.f);
		const float Turn = Mess.FRandRange(0.f, 360.f);
		if (i < First)
		{
			continue;
		}
		const double End = i < Old ? 0.0 : RYRouletteLook::DropEnd(i - Old);
		const float Falls = i < Old ? 0.f : RYRouletteLook::DropHeight * static_cast<float>(1.0 - FMath::Square(FMath::Clamp((Since - End) / RYRouletteLook::DropTime + 1.0, 0.0, 1.0)));
		DrawChip(ValueOf(i), At + Shift + FVector(0.f, 0.f, High * ChipHeight + Falls), Turn, Paint);
		++High;
	}
	return High * ChipHeight;
}

void ARouletteTable::DrawFrame(const FBox2D& Box, float Glow)
{
	constexpr double Thick = 0.8, High = 0.5, Inset = 0.9;
	const FVector2D Half = Box.GetExtent() - FVector2D(Inset), Middle = Box.GetCenter();
	const double Z = RYRoulette::Felt + 0.35 + 0.5 * High;
	for (const double Side : { -1.0, 1.0 })
	{
		BarsDrawn.Add(FTransform(FQuat::Identity, FVector(Middle.X, Middle.Y + Side * Half.Y, Z), FVector(2.0 * Half.X + Thick, Thick, High) * 0.01), RYRouletteLook::Gold, Glow, 1.f);
		BarsDrawn.Add(FTransform(FQuat::Identity, FVector(Middle.X + Side * Half.X, Middle.Y, Z), FVector(Thick, 2.0 * Half.Y - Thick, High) * 0.01), RYRouletteLook::Gold, Glow, 1.f);
	}
}

void ARouletteTable::NoteChips(bool bQuiet)
{
	const double Now = GetWorld()->GetTimeSeconds();
	TArray<FSeenPile> Then;
	int32 Sounds = 0;
	for (const FRoulettePlayer& Player : Shown.Players)
	{
		for (const FRYRoulettePile& Pile : Player.Piles)
		{
			const FSeenPile* Before = SeenPiles.FindByPredicate([&](const FSeenPile& S) { return S.Paint == Player.Paint && S.Field == Pile.Field; });
			FSeenPile& Seen = Then.AddDefaulted_GetRef();
			Seen = Before ? *Before : FSeenPile();
			Seen.Paint = Player.Paint;
			Seen.Field = Pile.Field;
			const int32 Had = Seen.Num;
			Seen.Num = Pile.Chips.Num();
			if (Seen.Num == Had)
			{
				continue;
			}
			Seen.Old = bQuiet ? Seen.Num : FMath::Min(Had, Seen.Num);
			Seen.At = Now;
			if (!bQuiet && Sounds++ < 3)
			{
				ChipSound(FVector(RYCasino::FieldMiddle(Pile.Field), RYRoulette::Felt), Seen.Num > Had ? 0.8f : 0.5f);
			}
		}
	}
	if (!bQuiet && Sounds == 0 && Then.Num() < SeenPiles.Num())
	{
		ChipSound(FVector(RYCasino::FieldMiddle(SeenPiles[0].Field), RYRoulette::Felt), 0.5f); // the last chip of a pile, or all of them, were taken back
	}
	SeenPiles = MoveTemp(Then);
}

bool ARouletteTable::DrawTable(double Now)
{
	const bool bResult = Shown.Phase == ERoulettePhase::Result;
	const double Age = bResult ? Now - (Shown.PhaseEnd - RYRoulette::ResultTime) : 0.0;
	const FRoulettePlayer* Me = Mine();
	const bool bPointing = Me && IsBetting() && Pointed >= 0 && Pointed < RYCasino::NumFields;

	uint8 Piles[RYCasino::NumFields] = {}, Drawn[RYCasino::NumFields] = {};
	for (const FRoulettePlayer& Player : Shown.Players)
	{
		for (const FRYRoulettePile& Pile : Player.Piles)
		{
			if (Pile.Field < RYCasino::NumFields)
			{
				++Piles[Pile.Field];
			}
		}
	}
	const RYRouletteBets::FLaw Law = HouseLaw();
	bool bAnyPile = false, bMine = false;
	float HoverOver = 0.f;
	FVector2D HoverAt = bPointing ? RYCasino::FieldMiddle(Pointed) : FVector2D::ZeroVector;
	for (const FRoulettePlayer& Player : Shown.Players)
	{
		int32 Won = 0;
		for (const FRYRoulettePile& Pile : Player.Piles)
		{
			if (Pile.Field >= RYCasino::NumFields)
			{
				continue;
			}
			bAnyPile = true;
			const FVector At(RYCasino::FieldMiddle(Pile.Field) + RYRouletteLook::Beside(Piles[Pile.Field], Drawn[Pile.Field]++), RYRoulette::Felt + 0.1f);
			if (!bResult)
			{
				const float High = DrawPile(Player, Pile, At);
				if (bPointing && Pile.Field == Pointed && !bMine)
				{
					bMine = &Player == Me; // over his own pile, else over the highest one
					HoverOver = bMine ? High : FMath::Max(HoverOver, High);
					HoverAt = bMine ? FVector2D(At) : HoverAt;
				}
				continue;
			}
			const int32 Pays = RYCasino::FieldPays(Pile.Field, Shown.Number);
			if (Pays == 0)
			{
				if (Age < RYRoulette::SweepEnd)
				{
					DrawPile(Player, Pile, FMath::Lerp(At, RYRoulette::BankPlace, RYRoulette::Ease(Age, RYRoulette::SweepStart, RYRoulette::SweepEnd)));
				}
				continue;
			}
			const float Way = RYRoulette::Ease(Age, RYRoulette::HomeStart, RYRoulette::HomeEnd);
			if (Way < 1.f)
			{
				const FVector Home = OwnerSide(Player.Who) + FVector(9.f * (Won % 4), 0.f, 0.f);
				++Won;
				DrawPile(Player, Pile, FMath::Lerp(At, Home, Way));
				if (Age > RYRoulette::PayStart)
				{
					const FVector Paid = FMath::Lerp(RYRoulette::BankPlace, At + FVector(0.f, At.Y > 0.f ? 4.4f : -4.4f, 0.f), RYRoulette::Ease(Age, RYRoulette::PayStart, RYRoulette::PayEnd));
					DrawAmount(RYRouletteBets::Worth(Pile, Law) * (Pays - 1), FMath::Lerp(Paid, Home + FVector(4.4f, 0.f, 0.f), Way), RYRouletteLook::PaintOf(Player.Paint), RYRouletteLook::TallestPay);
				}
			}
		}
	}
	if (bResult)
	{
		const double Moments[4] = { RYRoulette::DollyEnd, RYRoulette::SweepStart, RYRoulette::PayStart, RYRoulette::HomeStart };
		while (SoundStep < 4 && Age > Moments[SoundStep])
		{
			if (SoundStep == 0)
			{
				ChipSound(FVector(RYCasino::FieldMiddle(Shown.Number), RYRoulette::Felt), 0.7f);
			}
			else if (bAnyPile)
			{
				PlayAt(SweepSound, ERYProcSfx::Rustle, RYRoulette::BankPlace, SoundStep == 1 ? 0.8f : 0.55f, 0.92f + 0.08f * SoundStep);
			}
			if (SoundStep == 2)
			{
				Cheer();
			}
			++SoundStep;
		}
	}

	// The numbers his next chip would play for, and the chip itself hovering over its place
	const float Breath = FMath::Sin(static_cast<float>(FMath::Fmod(GetWorld()->GetTimeSeconds(), 1000.0)) * 5.f);
	if (bPointing)
	{
		const bool bOne = Pointed < RYCasino::NumPockets;
		for (int32 Number = 0; Number < RYCasino::NumPockets; ++Number)
		{
			if (RYCasino::FieldCovers(Pointed, Number))
			{
				DrawFrame(RYCasino::FieldBox(Number), bOne ? 1.3f : 1.f);
			}
		}
		if (!bOne && Pointed < RYCasino::FirstSplit)
		{
			DrawFrame(RYCasino::FieldBox(Pointed), 1.3f);
		}
		const TArray<int32>& Values = Rules().RouletteChips;
		if (Values.IsValidIndex(ChipChoice))
		{
			DrawChip(Values[ChipChoice], FVector(HoverAt, RYRoulette::Felt + HoverOver + 3.4f + 0.5f * Breath), 0.f, RYRouletteLook::PaintOf(Me->Paint), 0.12f);
		}
	}
	else if (bResult && Age > RYRoulette::DollyEnd)
	{
		DrawFrame(RYCasino::FieldBox(Shown.Number), 1.2f + 0.4f * Breath);
	}

	// Everybody at the table has a button of his colour beyond the numbers; it is pushed forward and shines when he waits for nothing more
	bool bMoving = false;
	int32 Nth = 0;
	for (const FRoulettePlayer& Player : Shown.Players)
	{
		float& Pushed = ButtonsPushed[Player.Paint % NumPaints];
		const float To = Player.bHere && Player.bReady ? 1.f : 0.f;
		Pushed = FMath::FInterpConstantTo(Pushed, To, GetWorld()->GetDeltaSeconds(), 5.f);
		bMoving |= Pushed != To;
		if (Player.bHere)
		{
			const FVector At(200.f + 10.5f * Nth++, -43.5f + 4.f * Pushed, RYRoulette::Felt);
			RoundsDrawn.Add(FTransform(FQuat::Identity, At + FVector(0.f, 0.f, 0.3f), RYRouletteLook::Disc(3.1f, 0.6f)), RYRouletteLook::Gold, 0.5f * Pushed, 1.f);
			RoundsDrawn.Add(FTransform(FQuat::Identity, At + FVector(0.f, 0.f, 0.7f), RYRouletteLook::Disc(2.5f, 0.9f)), RYRouletteLook::PaintOf(Player.Paint), 0.35f * Pushed);
		}
	}

	for (int32 Kind = 0; Kind < NumChipKinds; ++Kind)
	{
		ChipsDrawn[Kind].Show(ChipMeshes[Kind]);
	}

	Dolly->SetVisibility(bResult && Age > RYRoulette::DollyStart);
	if (bResult)
	{
		const FVector2D Spot = RYCasino::FieldMiddle(Shown.Number);
		Dolly->SetRelativeLocation(FVector(Spot.X, Spot.Y - 3.6, RYRoulette::Felt + 0.1 + 14.0 * (1.0 - RYRoulette::Ease(Age, RYRoulette::DollyStart, RYRoulette::DollyEnd))));
	}
	return bMoving;
}

FVector ARouletteTable::OwnerSide(const ACH_Prisoner* Who) const
{
	const FVector At = IsValid(Who) ? GetActorTransform().InverseTransformPosition(Who->GetActorLocation()) : FVector(180.f, 90.f, 0.f);
	return FVector(FMath::Clamp(At.X, 40.0, 290.0), FMath::Clamp(At.Y, -52.0, 52.0), RYRoulette::Felt + 0.1f);
}

void ARouletteTable::Cheer() const
{
	const RYRouletteBets::FLaw Law = HouseLaw();
	bool bAny = false, bBig = false, bMine = false;
	for (const FRoulettePlayer& Player : Shown.Players)
	{
		const int32 Staked = RYRouletteBets::Total(Player.Piles, Law), Back = RYRouletteBets::Back(Player.Piles, Law, Shown.Number);
		bAny |= Back > Staked;
		bBig |= IsBigWin(Rules(), Staked, Back);
		bMine |= Back > Staked && LocalPlayer.IsValid() && Player.Who == LocalPlayer.Get();
	}
	if (!bAny)
	{
		return;
	}
	WinBurst(FVector(RYCasino::FieldMiddle(Shown.Number), RYRoulette::Felt + 2.f), bBig ? 22 : 10);
	if (bBig || bMine)
	{
		PlayAt(bBig ? JackpotSound : WinSound, ERYProcSfx::Ratchet, RYRoulette::BankPlace, bBig ? 0.9f : 0.6f);
	}
}

// ----------------------------------------------------------------------------------------------------------- the board

void ARouletteTable::DrawBoard(double Now)
{
	using namespace RYRouletteLook;
	const double Time = GetWorld()->GetTimeSeconds();
	// The new number hangs there as soon as the ball lies still: the server adds it to the last ones a little later
	const bool bRuns = Shown.Phase == ERoulettePhase::Spin, bFresh = bRuns && BallLies(Now);
	TArray<uint8> Numbers;
	if (bFresh)
	{
		Numbers.Add(Shown.Number);
	}
	Numbers.Append(Shown.Last);
	Numbers.SetNum(FMath::Min(Numbers.Num(), NumTags));
	if (Numbers != BoardNumbers)
	{
		// One more than before: the others make room for it. Anything else (somebody comes later) hangs there at once
		bool bOneMore = Numbers.Num() == FMath::Min(BoardNumbers.Num() + 1, NumTags);
		for (int32 i = 1; bOneMore && i < Numbers.Num(); ++i)
		{
			bOneMore = Numbers[i] == BoardNumbers[i - 1];
		}
		BoardSlideAt = bOneMore ? Time : -10.0;
		BoardNumbers = MoveTemp(Numbers);
		for (int32 i = 0; i < NumTags; ++i)
		{
			const bool bThere = BoardNumbers.IsValidIndex(i);
			TagTexts[i]->SetVisibility(bThere);
			if (bThere)
			{
				TagTexts[i]->SetText(FText::FromString(FString::FromInt(BoardNumbers[i])));
			}
		}
		if (bOneMore)
		{
			ChipSound(BoardPlace, 0.45f);
		}
	}

	const FTransform Frame = Board();
	const auto Round = [&](const FVector& At, const FRotator& Turn, const FVector& Size, const FLinearColor& Paint, float Glow, float Metal)
	{
		RoundsDrawn.Add(FTransform(Turn, At, Size) * Frame, Paint, Glow, Metal);
	};
	for (const float Side : { -1.f, 1.f })
	{
		// A rail at its upper and at its lower edge with a ball at each end, the post it turns on, and the post's foot on the rim
		const float Edge = Side * 0.5f * BoardHigh;
		Round(FVector(0.f, 0.f, Edge), Lengthwise, Disc(1.25f, BoardLong + 0.6f), Brass, 0.f, 1.f);
		for (const float End : { -1.f, 1.f })
		{
			Round(FVector(0.f, End * 0.5f * BoardLong, Edge), Lengthwise, Disc(1.75f, 1.6f), Brass, 0.f, 1.f);
		}
		Round(FVector(0.f, Side * (0.5f * BoardLong + 1.f), 0.f), Lengthwise, Disc(1.3f, 2.6f), Brass, 0.f, 1.f);
		const FVector Post(BoardPlace.X + Side * PostOut, BoardPlace.Y, 0.f);
		RoundsDrawn.Add(FTransform(FQuat::Identity, Post + FVector(0.f, 0.f, 0.5f * (RimTop + PostTop)), Disc(1.f, PostTop - RimTop)), Brass, 0.f, 1.f);
		RoundsDrawn.Add(FTransform(FQuat::Identity, Post + FVector(0.f, 0.f, RimTop + 0.4f), Disc(2.6f, 0.9f)), Brass, 0.f, 1.f);
		RoundsDrawn.Add(FTransform(FQuat::Identity, Post + FVector(0.f, 0.f, PostTop - 0.3f), Disc(1.6f, 0.7f)), Brass, 0.f, 1.f);
	}

	// The table's cloth on the wood: red, black and green tags all stand out from it
	BarsDrawn.Add(FTransform(FQuat::Identity, FVector(0.5f * BoardThick, 0.f, 0.f), FVector(0.3f, BoardLong - 2.4f, BoardHigh - 3.f) * 0.01f) * Frame, Baize);

	const float Way = RYRoulette::Ease(Time - BoardSlideAt, 0.0, SlideTime);
	const float Face = TagScale * ChipHeight;
	const int32 Newest = Shown.Round - (bRuns && !bFresh ? 1 : 0);
	Round(TagAt(0) + FVector(0.1f, 0.f, 0.f), FaceOut, Disc(5.4f, 0.4f), Gold, 0.05f, 1.f); // the newest number's place
	for (int32 i = 0; i < NumTags; ++i)
	{
		const FVector Place = TagAt(i);
		if (!BoardNumbers.IsValidIndex(i))
		{
			Round(Place + FVector(0.5f, 0.f, 3.8f), FaceOut, Disc(0.5f, 1.2f), Brass, 0.f, 1.f); // an empty nail
			continue;
		}
		FVector At = Place;
		if (Way < 1.f)
		{
			At = i == 0 ? FMath::Lerp(Place + FVector(12.f, 0.f, 6.f), Place, Way) : FMath::Lerp(TagAt(i - 1), Place, Way) + FVector(3.f * FMath::Sin(UE_PI * Way), 0.f, 0.f);
		}
		const int32 Number = BoardNumbers[i];
		FRandomStream Crooked(((Newest - i) & 255) * 7919 + Number + 1);
		const FTransform Hangs = FTransform(FQuat(FVector::XAxisVector, FMath::DegreesToRadians(Crooked.FRandRange(-4.f, 4.f))), At) * Frame;
		const FLinearColor Paint = PocketPaint(Number);
		TagsDrawn.Add(FTransform(FaceOut.Quaternion(), FVector::ZeroVector, FVector(TagScale)) * Hangs, Paint);
		RoundsDrawn.Add(FTransform(FaceOut, FVector(Face + 0.05f, 0.f, 0.f), Disc(TagFace, 0.24f)) * Hangs, Paint);
		RoundsDrawn.Add(FTransform(FaceOut, FVector(Face + 0.1f, 0.f, 4.25f), Disc(0.5f, 0.5f)) * Hangs, Brass, 0.f, 1.f);
		TagTexts[i]->SetRelativeTransform(FTransform(FQuat::Identity, FVector(Face + 0.25f, 0.f, 0.f)) * Hangs);
	}
	TagsDrawn.Show(TagMesh);
	RoundsDrawn.Show(RoundMesh); // the players' buttons too
	BarsDrawn.Show(BarMesh);     // and the frames on the cloth
}
