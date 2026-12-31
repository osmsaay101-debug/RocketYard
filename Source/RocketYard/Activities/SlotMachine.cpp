#include "Activities/SlotMachine.h"

#include "Activities/CasinoRules.h"
#include "Animation/RYRagdoll.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "AI_And_Events/DockNpc.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYFirstPersonHands.h"
#include "Tactile/RYTactileComponent.h"

namespace RYSlot
{
	// In the machine's space: the floor behind it, +X towards the player (SM_Boat_Casino_Games has the holes for these)
	const FVector ReelPlace(33.5f, 0.f, 108.f);
	constexpr float ReelGap = 16.f;
	const FVector LeverPlace(25.f, -36.5f, 95.f);
	const FVector SirenPlace(21.f, 0.f, 183.6f);
	const FVector TrayPlace(52.f, 0.f, 62.f);

	// G-365. The stool of the model stands 91 cm before the machine's back and its top is 65 cm high; the clip (Sit_Bar) sits 79 cm over its floor
	const FVector StoolPlace(91.f, 0.f, 0.f);
	const FVector SeatPlace(93.f, 0.f, -14.f);
	const FVector SeatEye(-8.0, 0.0, 146.0);
	constexpr float SeatPitch = -14.f;
	const FVector BallOnLever(0.f, -2.85f, 35.5f);
	/** Seconds after the pull at which the hand lets the lever go up again by itself */
	constexpr double LetGo = 0.42;

	constexpr double LeverDown = 0.20, LeverHold = 0.10, LeverUp = 0.55;
	constexpr double SpinStart = 0.16; // the reels let go when the lever is nearly down
	constexpr double WobbleTime = 0.28;
	constexpr double CheerTime = 3.0;
	constexpr int32 JackpotTimes = 12;

	/** A pitch that shows this picture in front */
	float PitchOf(int32 Stop) { return -360.f / RYCasino::NumStops * Stop; }

	const TCHAR* SymbolName(ESlotSymbol Symbol)
	{
		switch (Symbol)
		{
		case ESlotSymbol::Seven: return TEXT("Yedi");
		case ESlotSymbol::Bar: return TEXT("Bar");
		case ESlotSymbol::Bell: return TEXT("Zil");
		case ESlotSymbol::Clover: return TEXT("Yonca");
		case ESlotSymbol::Lemon: return TEXT("Limon");
		default: return TEXT("Kiraz");
		}
	}
}

ASlotMachine::ASlotMachine()
{
	PlayRange = 220.f;
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(32.f, 0.f, 95.f), FVector(34.f, 38.f, 95.f));
	for (int32 i = 0; i < 3; ++i)
	{
		Reels.Add(AddPart(*FString::Printf(TEXT("Reel%d"), i), TEXT("SM_Casino_SlotReel"), RYSlot::ReelPlace + FVector(0.f, (i - 1) * RYSlot::ReelGap, 0.f)));
		Reels[i]->SetCastShadow(false);
		Reels[i]->SetCullDistance(1500.f);
	}
	Lever = AddPart(TEXT("Lever"), TEXT("SM_Casino_SlotLever"), RYSlot::LeverPlace);
	Siren = AddPart(TEXT("Siren"), TEXT("SM_Casino_SlotSiren"), RYSlot::SirenPlace);
	Siren->SetVisibility(false);
	SeatPoint = CreateDefaultSubobject<USceneComponent>(TEXT("SeatPoint"));
	SeatPoint->SetupAttachment(RootComponent);
	SeatPoint->SetRelativeLocationAndRotation(RYSlot::SeatPlace, FRotator(0.f, 180.f, 0.f));
	OwnStool = AddPart(TEXT("OwnStool"), TEXT("SM_Casino_SlotStool"), RYSlot::StoolPlace);
	OwnStool->SetVisibility(false);

	LeverSound = CasinoSound(TEXT("SFX_Casino_SlotLever"));
	TickSound = CasinoSound(TEXT("SFX_Casino_SlotTick"));
	StopSound = CasinoSound(TEXT("SFX_Casino_SlotStop"));
	WinSound = CasinoSound(TEXT("SFX_Casino_Win"));
	JackpotSound = CasinoSound(TEXT("SFX_Casino_Jackpot"));
}

TArray<const FSlotPayRow*> ASlotMachine::Pays()
{
	TArray<const FSlotPayRow*> Out;
	if (const UDataTable* Table = LoadCasinoAsset<UDataTable>(TEXT("/Game/Data/DT_SlotPays.DT_SlotPays")))
	{
		for (const TPair<FName, uint8*>& Pair : Table->GetRowMap())
		{
			Out.Add(reinterpret_cast<const FSlotPayRow*>(Pair.Value));
		}
	}
	return Out;
}

void ASlotMachine::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASlotMachine, Spin);
	DOREPLIFETIME(ASlotMachine, Player);
}

void ASlotMachine::BeginPlay()
{
	Super::BeginPlay();
	SeenCount = Spin.Count;
	OwnStool->SetVisibility(Row == TEXT("slot_cash"));
	for (int32 i = 0; i < 3; ++i)
	{
		SetReel(i, RYSlot::PitchOf(Spin.Stops[i]));
	}
}

ASlotMachine* ASlotMachine::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<ASlotMachine>(Seat->GetOwner()) : nullptr;
}

FVector ASlotMachine::GetSeatEye()
{
	return RYSlot::SeatEye;
}

float ASlotMachine::GetSeatViewPitch()
{
	return RYSlot::SeatPitch;
}

bool ASlotMachine::GetPull(FVector& OutAt, FVector& OutThumb) const
{
	const double Age = ServerNow() - Spin.At;
	OutAt = Lever->GetComponentTransform().TransformPosition(RYSlot::BallOnLever);
	OutThumb = GetActorRightVector(); // he faces the machine: that is to his left
	return Spin.Count > 0 && Age >= 0.0 && Age < RYSlot::LetGo;
}

FText ASlotMachine::GetInteractPrompt_Implementation() const
{
	return FText::FromString(!IsOpen() ? TEXT("Slot makinesi (gece açılır)") : Player ? TEXT("Makine dolu") : TEXT("[E] Slot oyna"));
}

double ASlotMachine::StopTime(const FSlotSpin& Of, int32 Reel)
{
	const bool bPromising = RYCasino::SymbolAt(Of.Stops[0]) == RYCasino::SymbolAt(Of.Stops[1]);
	return RYSlot::SpinStart + 1.1 + 0.45 * Reel + (Reel == 2 && bPromising ? 0.9 : 0.0);
}

// ------------------------------------------------------------------------------------------------------------- server

void ASlotMachine::ServerUse(APC_PrisonerController* PC, ACH_Prisoner* Prisoner)
{
	if (IsAt(Player))
	{
		Tell(PC, TEXT("Bu makinede biri oynuyor."));
		return;
	}
	ServerPay();
	Release(); // whoever is left of the last one
	Prisoner->SitInSeat(SeatPoint, ERYSeatPose::BarStool); // G-365
	if (Prisoner->GetSeat() != SeatPoint)
	{
		return;
	}
	Player = Prisoner;
	LastAct = ServerNow();
	if (!Prisoner->GetTactileComponent()->ServerBeginSession(this))
	{
		Release();
	}
	StartWatch();
	ForceNetUpdate();
}

void ASlotMachine::Release()
{
	ACH_Prisoner* Prisoner = Player;
	Player = nullptr;
	ForceNetUpdate();
	if (!IsValid(Prisoner) || Prisoner->GetSeat() != SeatPoint)
	{
		return;
	}
	const FTransform Seat = SeatPoint->GetComponentTransform();
	Prisoner->LeaveSeat();
	if (RYRagdoll::IsActive(Prisoner))
	{
		return; // its own recovery puts the body back on its feet
	}
	// Behind the stool, where he came from; beside it when somebody stands there
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const double Floor = GetActorLocation().Z;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(SlotStandUp), false, Prisoner);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Prisoner->GetCapsuleComponent()->GetScaledCapsuleRadius(), HalfHeight);
	auto PutAt = [&](const FVector& Loc) { return Prisoner->TeleportTo(Loc, FRotator(0.f, Seat.Rotator().Yaw, 0.f), false, true); };
	bool bStands = false;
	for (const FVector2D& Spot : { FVector2D(-62.0, 0.0), FVector2D(-58.0, 42.0), FVector2D(-58.0, -42.0), FVector2D(-95.0, 0.0), FVector2D(-85.0, 70.0), FVector2D(-85.0, -70.0), FVector2D(-130.0, 0.0) })
	{
		FVector Loc = Seat.TransformPositionNoScale(FVector(Spot.X, Spot.Y, 0.0));
		Loc.Z = Floor + HalfHeight + 4.0;
		if (!GetWorld()->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params) && PutAt(Loc))
		{
			bStands = true;
			break;
		}
	}
	if (!bStands) // people all round him: up on the stool
	{
		PutAt(GetActorTransform().TransformPositionNoScale(RYSlot::StoolPlace) + FVector(0.f, 0.f, 66.f + HalfHeight));
	}
	if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	Prisoner->ForceNetUpdate();
}

bool ASlotMachine::ServerWatch()
{
	if (Player && !IsAt(Player))
	{
		Release();
	}
	else if (Player && !IsOpen()) // G-365: nobody sails away on the stool
	{
		TellPrisoner(Player, TEXT("Gemi kalkıyor, makineler kapandı."));
		Player->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Finished);
	}
	else if (Player && !bOpenSpin && ServerNow() - LastAct > Rules().IdleSeconds)
	{
		SendIdlerAway(Player);
	}
	return Player != nullptr;
}

void ASlotMachine::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	const TArray<int32>& Stakes = Rules().SlotStakes;
	const double Now = ServerNow();
	// How often: one spin at a time, by the server's clock
	if (!Prisoner || Prisoner != Player || !Stakes.IsValidIndex(Choice) || bOpenSpin || Now < Spin.At + StopTime(Spin, 2) + 0.15)
	{
		return;
	}
	LastAct = Now;
	if (!IsOpen())
	{
		Tell(PC, TEXT("Gemi kalkıyor, makineler kapandı."));
		Prisoner->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Finished);
		return;
	}
	const TArray<const FSlotPayRow*> Table = Pays();
	if (Table.Num() == 0)
	{
		Tell(PC, TEXT("Bu makine bozuk."));
		return;
	}
	if (!TakeCoins(Prisoner, Stakes[Choice]))
	{
		Tell(PC, TEXT("Paran yetmiyor."));
		return;
	}
	RYCasino::DrawSlot(Table, [] { return FMath::FRand(); }, Spin.Stops);
	++Spin.Count;
	Spin.Stake = Stakes[Choice];
	Spin.Won = Spin.Stake * RYCasino::SlotPays(Table, Spin.Stops);
	Spin.At = Now;
	bOpenSpin = true;
	Payee = FCasinoPayee(Prisoner);
	OnRep_Spin();
	ForceNetUpdate();
	WakeUp();
}

void ASlotMachine::ServerPay()
{
	if (bOpenSpin)
	{
		bOpenSpin = false;
		EndRound(GetWorld(), TEXT("slot"), Payee, Spin.Stake, Spin.Won);
	}
}

void ASlotMachine::ServerCutShort()
{
	if (bOpenSpin)
	{
		bOpenSpin = false;
		CutRound(GetWorld(), TEXT("slot"), Payee, Spin.Stake, Spin.Won);
	}
}

void ASlotMachine::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (bOpenSpin) // stepped away before the reels stood still
	{
		TellPrisoner(Payee.Body(), Spin.Won > 0 ? FString::Printf(TEXT("Slot: Toplam $%d kazandın."), Spin.Won) : FString::Printf(TEXT("Slot: -$%d"), Spin.Stake));
	}
	ServerPay();
	if (!IsAt(Player))
	{
		Release();
	}
}

// ------------------------------------------------------------------------------------------------------- every machine

void ASlotMachine::OnRep_Spin()
{
	if (!HasActorBegunPlay() || Spin.Count == SeenCount)
	{
		return;
	}
	SeenCount = Spin.Count;
	if (ServerNow() - Spin.At > 2.0 || GetNetMode() == NM_DedicatedServer)
	{
		for (int32 i = 0; i < 3; ++i)
		{
			SetReel(i, RYSlot::PitchOf(Spin.Stops[i]));
		}
		Stopped = 3;
		bCheered = true;
		WakeUp();
		return;
	}
	for (int32 i = 0; i < 3; ++i)
	{
		ReelFrom[i] = FMath::Fmod(ReelNow[i], 360.f);
	}
	Stopped = 0;
	bCheered = false;
	Siren->SetVisibility(false);
	PlayAt(LeverSound, ERYProcSfx::Ratchet, RYSlot::LeverPlace, 0.9f);
	WakeUp();
}

void ASlotMachine::SetReel(int32 Reel, float Pitch)
{
	ReelNow[Reel] = Pitch;
	Reels[Reel]->SetRelativeRotation(FRotator(FRotator::NormalizeAxis(Pitch), 0.f, 0.f).Quaternion());
}

bool ASlotMachine::TickGame(float DeltaSeconds)
{
	const double Age = ServerNow() - Spin.At;
	const bool bDone = Age > StopTime(Spin, 2);
	if (HasAuthority() && bDone)
	{
		ServerPay();
	}
	if (GetNetMode() == NM_DedicatedServer)
	{
		return bOpenSpin;
	}

	// The lever: down with the arm, back by its own spring
	const float Pulled = Age < 0.0 ? 0.f : Age < RYSlot::LeverDown ? FMath::InterpEaseIn(0.f, 1.f, static_cast<float>(Age / RYSlot::LeverDown), 1.6f)
		: Age < RYSlot::LeverDown + RYSlot::LeverHold ? 1.f : Age < RYSlot::LeverDown + RYSlot::LeverHold + RYSlot::LeverUp ? 1.f - FMath::InterpEaseOut(0.f, 1.f, static_cast<float>((Age - RYSlot::LeverDown - RYSlot::LeverHold) / RYSlot::LeverUp), 2.f) : 0.f;
	Lever->SetRelativeRotation(FRotator(-78.f * Pulled, 0.f, 0.f));

	for (int32 i = Stopped; i < 3; ++i)
	{
		const double End = StopTime(Spin, i);
		const double Way = (Age - RYSlot::SpinStart) / (End - RYSlot::SpinStart);
		// Downwards in front, whole turns more for the later ones
		const float Goal = RYSlot::PitchOf(Spin.Stops[i]);
		float Total = FMath::Fmod(Goal - ReelFrom[i], 360.f);
		Total = (Total > 0.f ? Total - 360.f : Total) - 360.f * (3 + i + (End > RYSlot::SpinStart + 2.5 ? 2 : 0));
		if (Way < 1.0)
		{
			const float Before = ReelNow[i];
			SetReel(i, ReelFrom[i] + Total * (Way <= 0.0 ? 0.f : 1.f - FMath::Pow(1.f - static_cast<float>(Way), 1.7f)));
			if (FMath::FloorToInt32(Before / 45.f) != FMath::FloorToInt32(ReelNow[i] / 45.f) && Ticks.TryPlay(GetWorld()->GetTimeSeconds(), 0.045f))
			{
				PlayAt(TickSound, ERYProcSfx::Click, RYSlot::ReelPlace, 0.35f, FMath::FRandRange(0.95f, 1.05f));
			}
		}
		else if (i == Stopped)
		{
			SetReel(i, Goal);
			++Stopped;
			PlayAt(StopSound, ERYProcSfx::Thud, RYSlot::ReelPlace, 0.7f, 1.f + 0.06f * i);
			if (ACH_Prisoner* Me = LocalPlayer.Get())
			{
				URYTactileFX::CameraKick(Me, FVector(0.f, 0.f, -0.25f), FRotator(-0.2f, 0.f, 0.f));
			}
		}
	}
	for (int32 i = 0; i < Stopped; ++i)
	{
		// caught by its brake: a short shiver
		const double Since = Age - StopTime(Spin, i);
		const float Shiver = Since < RYSlot::WobbleTime ? 5.f * static_cast<float>((1.0 - Since / RYSlot::WobbleTime) * FMath::Sin(Since * 45.0)) : 0.f;
		SetReel(i, RYSlot::PitchOf(Spin.Stops[i]) - Shiver);
	}

	const bool bJackpot = Spin.Won >= Spin.Stake * RYSlot::JackpotTimes && Spin.Won > 0;
	if (Stopped == 3 && !bCheered)
	{
		bCheered = true;
		if (Spin.Won > Spin.Stake)
		{
			const FTransform Here = GetActorTransform();
			PlayAt(bJackpot ? JackpotSound : WinSound, ERYProcSfx::Ratchet, RYSlot::TrayPlace, bJackpot ? 1.f : 0.8f);
			URYTactileFX::Burst(this, Here.TransformPosition(RYSlot::TrayPlace), Here.TransformVectorNoScale(FVector(0.6f, 0.f, 0.8f)), FRYBurstParams::Chips(FLinearColor(0.95f, 0.68f, 0.18f), bJackpot ? 24 : 9));
			if (bJackpot)
			{
				URYTactileFX::Flash(this, Here.TransformPosition(RYSlot::SirenPlace + FVector(20.f, 0.f, 10.f)), FLinearColor(1.f, 0.55f, 0.2f), 3000.f, 350.f, static_cast<float>(RYSlot::CheerTime), 0.6f);
			}
		}
	}
	const double Cheering = Age - StopTime(Spin, 2);
	const bool bLit = bCheered && Spin.Won > Spin.Stake && Cheering < (bJackpot ? RYSlot::CheerTime : 1.0) && FMath::Fmod(Cheering, 0.24) < 0.14;
	Siren->SetVisibility(bLit);
	return LocalPlayer.IsValid() || bOpenSpin || Age < StopTime(Spin, 2) + RYSlot::CheerTime + 0.2;
}

// ---------------------------------------------------------------------------------------------------- the local player

void ASlotMachine::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	const TArray<int32>& Stakes = Rules().SlotStakes;
	const double Now = GetWorld()->GetTimeSeconds();
	if (Action == ERYTactileAction::AltPress)
	{
		StakeChoice = (StakeChoice + 1) % Stakes.Num();
		PlayAt(TickSound, ERYProcSfx::Click, RYSlot::TrayPlace, 0.6f, 1.2f);
	}
	else if (Action == ERYTactileAction::Press && Now - SentTime > 0.4 && ServerNow() > Spin.At + StopTime(Spin, 2) + 0.15)
	{
		SentTime = Now;
		StakeChoice = FMath::Clamp(StakeChoice, 0, Stakes.Num() - 1);
		Prisoner->GetTactileComponent()->LocalSendChoice(this, StakeChoice);
		if (URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands(); Hands && CoinsOf(Prisoner) >= Stakes[StakeChoice])
		{
			Hands->PlayGesture(ERYHandGesture::Pull, GetActorTransform().TransformPosition(RYSlot::LeverPlace + FVector(6.f, 0.f, 34.f)));
		}
	}
}

bool ASlotMachine::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const TArray<int32>& Stakes = Rules().SlotStakes;
	const int32 Stake = Stakes[FMath::Clamp(StakeChoice, 0, Stakes.Num() - 1)];
	const bool bTurning = Stopped < 3;
	const int32 Coins = CoinsOf(Local);
	Out.Title = INVTEXT("SLOT");
	Out.bPanelAside = true;
	FString Table;
	for (const FSlotPayRow* Pay : Pays())
	{
		Table += FString::Printf(TEXT("%s%d %s: %d katı"), Table.IsEmpty() ? TEXT("") : TEXT("\n"), Pay->Count, RYSlot::SymbolName(Pay->Symbol), Pay->Pays);
	}
	Out.Subtitle = FText::FromString(Table);
	if (bTurning)
	{
		Out.Status = INVTEXT("Dönüyor...");
	}
	else if (Spin.Stake > 0 && ServerNow() - Spin.At < StopTime(Spin, 2) + 6.0)
	{
		Out.Status = FText::FromString(Spin.Won > Spin.Stake ? FString::Printf(TEXT("Kazandın! Toplam $%d"), Spin.Won) : Spin.Won > 0 ? FString(TEXT("Paran geri geldi")) : FString::Printf(TEXT("Olmadı: -$%d"), Spin.Stake));
		Out.StatusTone = Spin.Won > Spin.Stake ? ERYTactileHudTone::Good : Spin.Won > 0 ? ERYTactileHudTone::Neutral : ERYTactileHudTone::Bad;
	}
	else
	{
		Out.Status = FText::FromString(Coins < Stake ? TEXT("Bu bahse paran yetmiyor") : TEXT("Şansını dene"));
	}
	Out.Controls.Add(FRYTactileHudControl(RYMouse::Left(), FText::FromString(FString::Printf(TEXT("Kolu çek ($%d)"), Stake)), !bTurning && Coins >= Stake));
	Out.Controls.Add(FRYTactileHudControl(RYMouse::Right(), INVTEXT("Bahsi değiştir")));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Bırak")));
	return true;
}

FString ASlotMachine::GetTestState() const
{
	return FString::Printf(TEXT("%d %d %d %d %d %d %d"), Spin.Count, Spin.Stops[0], Spin.Stops[1], Spin.Stops[2], Spin.Stake, Spin.Won, Stopped < 3 ? 1 : 0);
}
