// Rocket Yard - G-168: the player at the roulette table: his view, his pointer, his keys and the line of help. Nothing here decides anything; every key
// sends one number (RYRouletteBets) that the server checks.
#include "Activities/RouletteTable.h"

#include "Activities/CasinoRules.h"
#include "Activities/RouletteLayout.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileComponent.h"

namespace RYRouletteView
{
	/** In the table's space. Whoever stands at it sees the same two pictures, wherever he stands: over the players' heads, from the side the print is read from */
	struct FView
	{
		FVector Eye;
		FRotator Look;
		float Fov;
	};
	const FView Cloth{ FVector(178.f, 91.f, 222.f), FRotator(-52.f, -90.f, 0.f), 78.f };
	const FView Wheel{ FVector(84.f, 100.f, 215.f), FRotator(-48.f, -93.f, 0.f), 72.f };
	const FVector ClothMiddle(196.f, 0.f, RYRoulette::Felt);
	/** Degrees of the look that the pointer moves for one degree of the mouse (as in the seated games) */
	constexpr double PointerSpeed = 1.0;
	constexpr double SendPause = 0.12;
	/** On the floor: who stands here has his head between the views and the table */
	const FBox2D NearSide(FVector2D(-70.f, 20.f), FVector2D(420.f, 260.f));
}

const FRoulettePlayer* ARouletteTable::Mine() const
{
	const ACH_Prisoner* Me = LocalPlayer.Get();
	return Me ? Shown.Players.FindByPredicate([Me](const FRoulettePlayer& P) { return P.Who == Me; }) : nullptr;
}

float ARouletteTable::WheelShare(double Now) const
{
	const double Pushed = Shown.SpinAt - RYRoulette::PushTime, Known = Shown.PhaseEnd - RYRoulette::ResultTime;
	return Shown.Phase == ERoulettePhase::Spin ? RYRoulette::Ease(Now, Pushed, Pushed + RYRoulette::ToWheel)
		: Shown.Phase == ERoulettePhase::Result ? 1.f - RYRoulette::Ease(Now, Known, Known + RYRoulette::ToCloth)
		: 0.f;
}

bool ARouletteTable::PointerMeets(float Height, FVector& Out) const
{
	const FVector Eye = RYRouletteView::Cloth.Eye;
	const FVector Way = RYRouletteView::Cloth.Look.RotateVector(FVector(1.0, Pointer.X, Pointer.Y));
	if (Way.Z > -0.01)
	{
		return false;
	}
	Out = Eye + Way * ((Height - Eye.Z) / Way.Z);
	return true;
}

void ARouletteTable::PointAt(const FVector& Spot)
{
	const FVector To = RYRouletteView::Cloth.Look.UnrotateVector(Spot - RYRouletteView::Cloth.Eye);
	if (To.X > 1.0)
	{
		Pointer = FVector2D(To.Y / To.X, To.Z / To.X);
	}
}

void ARouletteTable::PointForTest(int32 Field)
{
	PointAt(Field == OnWheel ? FVector(RYRoulette::WheelPlace.X, RYRoulette::WheelPlace.Y, RYRoulette::WheelRim) : FVector(RYCasino::FieldMiddle(Field), RYRoulette::Felt));
}

FVector ARouletteTable::GetViewSpot(bool bWheel) const
{
	return GetActorTransform().TransformPosition(bWheel ? RYRouletteView::Wheel.Eye : RYRouletteView::Cloth.Eye);
}

void ARouletteTable::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	Super::TactileLocalBegin(Prisoner);
	bWasThirdPerson = Prisoner && Prisoner->IsThirdPerson();
	if (bWasThirdPerson)
	{
		Prisoner->ToggleCameraPerspective(); // his own head would be in the way
	}
	PointAt(RYRouletteView::ClothMiddle);
	Pointed = INDEX_NONE;
	SightTime = GetWorld()->GetTimeSeconds() + 0.2; // the camera is on its way up
}

void ARouletteTable::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	if (bWasThirdPerson && Prisoner && !Prisoner->IsThirdPerson())
	{
		Prisoner->ToggleCameraPerspective();
	}
	bWasThirdPerson = false;
	Pointed = INDEX_NONE;
	ClearSight(nullptr);
	Super::TactileLocalEnd(Prisoner);
}

void ARouletteTable::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	ClearSight(nullptr);
	Super::EndPlay(EndPlayReason);
}

void ARouletteTable::ClearSight(const ACH_Prisoner* Prisoner)
{
	if (APlayerController* Before = SightOf.Get())
	{
		for (const TWeakObjectPtr<AActor>& Old : OutOfSight)
		{
			Before->HiddenActors.Remove(Old.Get());
		}
	}
	OutOfSight.Reset();
	APlayerController* PC = Prisoner ? Cast<APlayerController>(Prisoner->GetController()) : nullptr;
	SightOf = PC;
	if (!PC)
	{
		return;
	}
	const auto Hide = [this, PC](AActor* Who)
	{
		if (Who && !PC->HiddenActors.Contains(Who))
		{
			PC->HiddenActors.Add(Who);
			OutOfSight.Add(Who);
		}
	};
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		if (*It != Prisoner && RYRouletteView::NearSide.IsInside(FVector2D(GetActorTransform().InverseTransformPosition(It->GetActorLocation()))))
		{
			Hide(*It);
			TArray<AActor*> Carried;
			It->GetAttachedActors(Carried, true, true);
			for (AActor* Thing : Carried)
			{
				Hide(Thing);
			}
		}
	}
}

void ARouletteTable::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	const double Time = GetWorld()->GetTimeSeconds();
	if (Time >= SightTime)
	{
		SightTime = Time + 0.2;
		ClearSight(Prisoner);
	}
	Pointed = INDEX_NONE;
	FVector Spot;
	if (IsBetting())
	{
		if (PointerMeets(RYRoulette::WheelRim, Spot) && FVector::Dist2D(Spot, RYRoulette::WheelPlace) < RYRoulette::WheelRadius)
		{
			Pointed = OnWheel;
		}
		else if (PointerMeets(RYRoulette::Felt, Spot))
		{
			Pointed = RYCasino::FieldAt(FVector2D(Spot));
		}
	}
	// The view follows from the phase and the shared clock alone: whoever joins in the middle has the right one. When nobody holds it any more
	// (he steps back, is tased, the ship leaves), the camera goes back to his eyes by itself
	if (URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr)
	{
		const RYRouletteView::FView& A = RYRouletteView::Cloth;
		const RYRouletteView::FView& B = RYRouletteView::Wheel;
		const float Share = WheelShare(ServerNow());
		const FTransform Table = GetActorTransform();
		Tactile->LocalHoldCloseUp(Table.TransformPosition(FMath::Lerp(A.Eye, B.Eye, Share)), Table.TransformRotation(FMath::Lerp(A.Look, B.Look, Share).Quaternion()).Rotator(),
			FMath::Lerp(A.Fov, B.Fov, Share));
	}
}

bool ARouletteTable::TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move)
{
	if (IsBetting())
	{
		// Never off the screen: a narrow window shows less of the sides
		const double High = FMath::Tan(FMath::DegreesToRadians(RYRouletteView::Cloth.Fov * 0.5)) * 9.0 / 16.0;
		double Wide = High * 16.0 / 9.0;
		const APlayerController* PC = Prisoner ? Cast<APlayerController>(Prisoner->GetController()) : nullptr;
		int32 X = 0, Y = 0;
		if (PC)
		{
			PC->GetViewportSize(X, Y);
		}
		if (X > 0 && Y > 0)
		{
			Wide = FMath::Min(Wide, High * X / Y);
		}
		Pointer += Move * (FMath::DegreesToRadians(RYRouletteView::PointerSpeed) * High * 16.0 / 9.0);
		Pointer.X = FMath::Clamp(Pointer.X, -Wide * 0.97, Wide * 0.97);
		Pointer.Y = FMath::Clamp(Pointer.Y, -High * 0.96, High * 0.96);
	}
	return true; // the view never turns with the mouse here
}

bool ARouletteTable::TactilePointer(FVector& OutAt) const
{
	FVector Spot;
	if (!IsBetting() || !PointerMeets(Pointed == OnWheel ? RYRoulette::WheelRim : RYRoulette::Felt, Spot))
	{
		Spot = RYRouletteView::Cloth.Eye + FVector(0.f, 500.f, 500.f); // behind him: no pointer, and no crosshair either
	}
	OutAt = GetActorTransform().TransformPosition(Spot);
	return true;
}

void ARouletteTable::Send(int32 Choice)
{
	ACH_Prisoner* Prisoner = LocalPlayer.Get();
	const double Now = GetWorld()->GetTimeSeconds();
	if (Prisoner && IsBetting() && Now - SentTime >= RYRouletteView::SendPause)
	{
		SentTime = Now;
		Prisoner->GetTactileComponent()->LocalSendChoice(this, Choice);
	}
}

void ARouletteTable::ChooseChip(int32 Choice)
{
	if (Choice != ChipChoice && Rules().RouletteChips.IsValidIndex(Choice))
	{
		ChipChoice = Choice;
		ChipSound(OwnerSide(LocalPlayer.Get()), 0.5f);
	}
}

void ARouletteTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (!IsBetting())
	{
		return;
	}
	const bool bField = Pointed >= 0 && Pointed < RYCasino::NumFields;
	if (Action == ERYTactileAction::Press)
	{
		if (Pointed == OnWheel)
		{
			Send(RYRouletteBets::Ready);
		}
		else if (bField)
		{
			Send(RYRouletteBets::Lay(Pointed, ChipChoice));
		}
	}
	else if (Action == ERYTactileAction::AltPress)
	{
		// Over his own chips the right button takes the last one back, anywhere else it is the next kind of chip
		const FRoulettePlayer* Me = Mine();
		if (bField && Me && RYRouletteBets::On(Me->Piles, Pointed))
		{
			Send(RYRouletteBets::Take(Pointed));
		}
		else
		{
			ChooseChip((ChipChoice + 1) % FMath::Max(1, Rules().RouletteChips.Num()));
		}
	}
}

bool ARouletteTable::TactileLocalScroll(ACH_Prisoner* Prisoner, int32 Up)
{
	if (IsBetting())
	{
		ChooseChip(ChipChoice + FMath::Clamp(Up, -1, 1));
	}
	return true;
}

bool ARouletteTable::TactileLocalKey(ACH_Prisoner* Prisoner, const FKey& Key)
{
	const int32 Choice = Key == EKeys::SpaceBar ? RYRouletteBets::Ready
		: Key == EKeys::R ? RYRouletteBets::Repeat
		: Key == EKeys::X ? RYRouletteBets::Double
		: Key == EKeys::C ? RYRouletteBets::Clear
		: INDEX_NONE;
	if (Choice != INDEX_NONE)
	{
		Send(Choice);
	}
	return Choice != INDEX_NONE || Key == EKeys::LeftControl; // no jump, no other camera, no crouching while he plays
}

bool ARouletteTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const RYRouletteBets::FLaw Law = HouseLaw();
	const double Now = ServerNow();
	const FRoulettePlayer* Me = Shown.Players.FindByPredicate([Local](const FRoulettePlayer& P) { return P.Who == Local; });
	const int32 Staked = Me ? RYRouletteBets::Total(Me->Piles, Law) : 0;
	const bool bField = Pointed >= 0 && Pointed < RYCasino::NumFields;
	const FRYRoulettePile* Here = Me && bField ? RYRouletteBets::On(Me->Piles, Pointed) : nullptr;
	const auto Money = [](int32 Coins) { return FString::Printf(TEXT("$%d"), Coins); };
	Out.bThin = true;
	Out.Title = INVTEXT("RULET");
	switch (Shown.Phase)
	{
	case ERoulettePhase::Open:
	case ERoulettePhase::Bets:
	{
		const bool bReady = Me && Me->bReady;
		Out.Status = FText::FromString(!IsOpen() ? FString(TEXT("Gemi kalkıyor, masa kapandı"))
			: bField ? FString::Printf(TEXT("%s: %d katı"), *RYCasino::FieldName(Pointed), RYCasino::FieldTimes(Pointed)) + (Here ? TEXT(" · ") + Money(RYRouletteBets::Worth(*Here, Law)) : FString())
			: bReady ? FString(TEXT("Hazırsın"))
			: FString(TEXT("Bahisler açık")));
		Out.StatusTone = bReady && !bField ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		FString Line = Staked > 0 ? TEXT("Masada ") + Money(Staked) : FString();
		if (Shown.Phase == ERoulettePhase::Bets)
		{
			int32 There = 0, Ready = 0;
			for (const FRoulettePlayer& Player : Shown.Players)
			{
				There += Player.bHere ? 1 : 0;
				Ready += Player.bHere && Player.bReady ? 1 : 0;
			}
			Line += FString::Printf(TEXT("%sHazır %d/%d · %d sn"), Line.IsEmpty() ? TEXT("") : TEXT(" · "), Ready, There, FMath::Max(0, FMath::CeilToInt32(Shown.PhaseEnd - Now)));
		}
		Out.Subtitle = FText::FromString(Line);

		const FText Chip = FText::FromString(Law.Chips.IsValidIndex(ChipChoice) ? Money(Law.Chips[ChipChoice]) : FString());
		Out.Controls.Add(Pointed == OnWheel ? FRYTactileHudControl(RYMouse::Left(), INVTEXT("Hazırım"), Shown.Phase == ERoulettePhase::Bets && !bReady)
			: FRYTactileHudControl(RYMouse::Left(), FText::Format(INVTEXT("{0} koy"), Chip), bField));
		Out.Controls.Add(Here ? FRYTactileHudControl(RYMouse::Right(), INVTEXT("Geri al"), true) : FRYTactileHudControl(RYMouse::Wheel(), INVTEXT("Fiş seç")));
		if (Staked > 0)
		{
			Out.Controls.Add(FRYTactileHudControl(INVTEXT("X"), INVTEXT("2 katı")));
			Out.Controls.Add(FRYTactileHudControl(INVTEXT("C"), INVTEXT("Temizle")));
		}
		else if (Me && Me->LastStake > 0)
		{
			Out.Controls.Add(FRYTactileHudControl(INVTEXT("R"), FText::Format(INVTEXT("Tekrarla {0}"), FText::FromString(Money(Me->LastStake)))));
		}
		if (Shown.Phase == ERoulettePhase::Bets && !bReady)
		{
			Out.Controls.Add(FRYTactileHudControl(INVTEXT("BOŞLUK"), INVTEXT("Hazırım")));
		}
		break;
	}
	default:
	{
		const bool bResult = Shown.Phase == ERoulettePhase::Result;
		Out.Status = BallLies(Now) ? FText::FromString(RYRoulette::NumberText(Shown.Number)) : INVTEXT("Bahisler kapandı");
		if (Staked > 0)
		{
			const int32 Back = Me ? RYRouletteBets::Back(Me->Piles, Law, Shown.Number) : 0;
			Out.Subtitle = FText::FromString(!bResult ? TEXT("Masada ") + Money(Staked) : Back > 0 ? TEXT("Toplam ") + Money(Back) + TEXT(" kazandın") : TEXT("-") + Money(Staked));
			Out.StatusTone = !bResult || Back == Staked ? ERYTactileHudTone::Neutral : Back > Staked ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		}
		break;
	}
	}
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Bırak")));
	return true;
}
