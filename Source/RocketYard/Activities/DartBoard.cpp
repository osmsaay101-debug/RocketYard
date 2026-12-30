#include "Activities/DartBoard.h"
#include "Activities/DartRules.h"
#include "Activities/DormFixture.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "Player/RYHandRig.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace DartLocal
{
	/** Where the board hangs, in the space of the dorm's decoration (ADormFixture of the type Decor); from the cell model
	 *  (Tools/Blender/build_dorm_cell_decor_g47.py, cell 6). +X looks into the cell */
	const FTransform BoardHome(FRotator(0.f, -90.f, 0.f), FVector(-358.0, 511.6, 172.0));
	/** The dorm's floor in the same space */
	constexpr double FloorZ = 1.6;

	const FColor Chalk(226, 222, 208);
	/** The material slot of the flights (M_Dorm_DartFlight), tinted for each player */
	constexpr int32 FlightSlot = 1;
	const FLinearColor Flights[ADartBoard::MaxPlayers] = { FLinearColor(0.62f, 0.05f, 0.04f), FLinearColor(0.04f, 0.16f, 0.50f), FLinearColor(0.72f, 0.42f, 0.03f), FLinearColor(0.05f, 0.34f, 0.10f) };

	void Tell(const APawn* Who, const FString& Text)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Info);
		}
	}
}

ADartBoard::ADartBoard()
{
	bReplicates = true;
	SetNetUpdateFrequency(10.f);
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	ConstructorHelpers::FObjectFinder<UStaticMesh> BoardFinder(TEXT("/Game/Art/DormIsland/SM_Dorm_DartBoard.SM_Dorm_DartBoard"));
	ConstructorHelpers::FObjectFinder<UStaticMesh> DartFinder(TEXT("/Game/Art/DormIsland/SM_Dorm_Dart.SM_Dorm_Dart"));
	ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	DartMesh = DartFinder.Succeeded() ? DartFinder.Object : nullptr;

	auto MakeMesh = [this](const FName Name, UStaticMesh* Mesh)
	{
		UStaticMeshComponent* Made = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Made->SetupAttachment(Root);
		Made->SetStaticMesh(Mesh);
		Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Made->SetCanEverAffectNavigation(false);
		Made->SetCullDistance(3000.f);
		return Made;
	};
	Board = MakeMesh(TEXT("Board"), BoardFinder.Succeeded() ? BoardFinder.Object : nullptr);
	for (int32 i = 0; i < DartsATurn; ++i)
	{
		UStaticMeshComponent* Dart = MakeMesh(*FString::Printf(TEXT("Dart_%d"), i), DartMesh);
		Dart->SetVisibility(false);
		Stuck.Add(Dart);
	}
	Flying = MakeMesh(TEXT("Flying"), DartMesh);
	Flying->SetVisibility(false);
	InHand = MakeMesh(TEXT("InHand"), DartMesh);
	InHand->SetVisibility(false);
	InHand->SetCastShadow(false);

	Line = MakeMesh(TEXT("Line"), CubeFinder.Succeeded() ? CubeFinder.Object : nullptr);
	Line->SetCastShadow(false);
	Line->SetRelativeScale3D(FVector(0.022, 0.62, 0.002));

	UseBox = CreateDefaultSubobject<UBoxComponent>(TEXT("UseBox"));
	UseBox->SetupAttachment(Root);
	UseBox->SetRelativeLocation(FVector(4.0, 0.0, 0.0));
	UseBox->SetBoxExtent(FVector(6.0, 26.0, 26.0));
	UseBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	UseBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	UseBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	UseBox->SetGenerateOverlapEvents(false);
	UseBox->SetCanEverAffectNavigation(false);

	// Chalk on the wall, to the right of the board as the thrower sees it
	Slate = CreateDefaultSubobject<UTextRenderComponent>(TEXT("Slate"));
	Slate->SetupAttachment(Root);
	Slate->SetRelativeLocation(FVector(-2.0, -34.0, 22.0));
	Slate->SetHorizontalAlignment(EHTA_Left);
	Slate->SetVerticalAlignment(EVRTA_TextTop);
	Slate->SetWorldSize(5.5f);
	Slate->SetTextRenderColor(DartLocal::Chalk);
	Slate->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Slate->SetCastShadow(false);
	Slate->SetCullDistance(1800.f);
	Slate->SetText(FText::GetEmpty());
}

void ADartBoard::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADartBoard, Players);
	DOREPLIFETIME(ADartBoard, Turn);
	DOREPLIFETIME(ADartBoard, Thrown);
	DOREPLIFETIME(ADartBoard, Darts);
	DOREPLIFETIME(ADartBoard, LastLine);
}

void ADartBoard::SpawnAll(UWorld* World)
{
	if (!World)
	{
		return;
	}
	for (TActorIterator<ADormFixture> It(World); It; ++It)
	{
		if (It->GetType() == EDormFixture::Decor)
		{
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			World->SpawnActor<ADartBoard>(StaticClass(), DartLocal::BoardHome * It->GetActorTransform(), Params);
			return; // one board in the dorm
		}
	}
}

void ADartBoard::BeginPlay()
{
	Super::BeginPlay();
	Line->SetRelativeLocation(FVector(ThrowLine, 0.0, DartLocal::FloorZ + 0.1 - DartLocal::BoardHome.GetLocation().Z));
	if (UMaterialInstanceDynamic* Chalk = Line->CreateDynamicMaterialInstance(0))
	{
		Chalk->SetVectorParameterValue(TEXT("Color"), FLinearColor(DartLocal::Chalk) * 0.7f);
	}
	Refresh();
}

FVector ADartBoard::OnFace(const FVector2D& At, float Out) const
{
	// The thrower looks along -X, so his right is the board's -Y
	return GetActorTransform().TransformPositionNoScale(FVector(Out, -At.X, At.Y));
}

FTransform ADartBoard::DartPose(const FVector2D& At) const
{
	// Each hangs a little differently, the same on every machine: it comes from where it sticks
	const float Droop = 4.f + 5.f * FMath::Frac(FMath::Abs(At.X) * 0.37f);
	const float Turned = 9.f * (FMath::Frac(FMath::Abs(At.Y) * 0.53f) - 0.5f);
	const FQuat Pose = GetActorQuat() * FQuat(FRotator(-Droop * 0.4f, Turned, 45.f));
	return FTransform(Pose, OnFace(At, -1.2f));
}

FVector ADartBoard::TactileAnchor() const
{
	return GetActorLocation();
}

int32 ADartBoard::IndexOf(const ACH_Prisoner* Prisoner) const
{
	return Prisoner ? Players.IndexOfByPredicate([Prisoner](const FRYDartPlayer& P) { return P.Who == Prisoner; }) : INDEX_NONE;
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void ADartBoard::Interact_Implementation(AController* Interactor)
{
	// Who: the body of the one who pressed the key, on his feet, hands free. How far: the server's own look hit the board
	// (Server_TryInteract). How often: he is in once; the session keeps the rest.
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!HasAuthority() || !Tactile || Prisoner->IsTased() || Prisoner->IsHandsUp() || Prisoner->IsSeated() || Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish()
		|| Tactile->GetActiveStation() || IndexOf(Prisoner) != INDEX_NONE)
	{
		return;
	}
	if (Players.Num() >= MaxPlayers)
	{
		DartLocal::Tell(Prisoner, TEXT("Dart dolu, dört kişi oynuyor."));
		return;
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	if (!Tactile->ServerBeginSession(this))
	{
		return;
	}
	const bool bFirst = Players.Num() == 0;
	FRYDartPlayer& New = Players.AddDefaulted_GetRef();
	New.Who = Prisoner;
	New.Name = Prisoner->GetPlayerState() ? Prisoner->GetPlayerState()->GetPlayerName().Left(12) : FString(TEXT("?"));
	New.Left = StartPoints;
	if (bFirst)
	{
		Turn = 0;
		Thrown = 0;
		TurnBegan = StartPoints;
		LastLine.Reset();
		Darts.Reset();
	}
	OnRep_Game();
	ForceNetUpdate();
}

void ADartBoard::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	// Who, how far and how often: the session has checked them. Where he aims and how long he drew are the server's own measure
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	const int32 Me = IndexOf(Prisoner);
	if (Action != ERYTactileAction::Release || !Tactile || Me == INDEX_NONE || Me != Turn || bInAir || Thrown >= DartsATurn || GetWorldTimerManager().IsTimerActive(PullTimer))
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (GetActorTransform().InverseTransformPositionNoScale(Prisoner->GetActorLocation()).X < ThrowLine)
	{
		if (Now >= NextTooNear)
		{
			NextTooNear = Now + 2.0;
			DartLocal::Tell(Prisoner, TEXT("Çizginin gerisinden atılır."));
		}
		return;
	}
	FVector Hit;
	if (!Aim.HitPlane(GetActorLocation(), GetActorForwardVector(), Hit))
	{
		return; // he looks the other way
	}
	const FVector OnBoard = GetActorTransform().InverseTransformPositionNoScale(Hit);
	const double Held = Now - Tactile->GetPrimaryPressTime();
	const float Draw = FMath::Clamp(static_cast<float>(Held) / DrawSeconds, 0.f, 1.f);
	float Off = Draw - GoodDraw;
	Off = FMath::Sign(Off) * FMath::Max(0.f, FMath::Abs(Off) - DrawSlack);
	const float Tremble = HandSpreadCm * (1.f + 2.f * FMath::Clamp(static_cast<float>(Held) - DrawSeconds - 1.f, 0.f, 2.f)); // held too long
	// Two uniform numbers make one that lies mostly near the middle
	auto Wobble = [Tremble]() { return Tremble * (FMath::FRand() + FMath::FRand() - 1.f) * 2.f; };
	FVector2D At(-OnBoard.Y + Wobble(), OnBoard.Z + Off * DrawSpreadCm + Wobble());
	At.X = FMath::Clamp(At.X, -120.0, 120.0);
	At.Y = FMath::Clamp(At.Y, -110.0, 80.0);

	bInAir = true;
	Multicast_Throw(Aim.ViewLoc + Aim.ViewDir * 40.f - FVector(0.0, 0.0, 6.0), At);
	const TWeakObjectPtr<ACH_Prisoner> Thrower = Prisoner;
	GetWorldTimerManager().SetTimer(LandTimer, FTimerDelegate::CreateWeakLambda(this, [this, Thrower, At]() { Land(Thrower.Get(), At); }), FlightSeconds, false);
}

void ADartBoard::Debug_Stick(ACH_Prisoner* Prisoner, float Right, float Up)
{
	if (HasAuthority() && IndexOf(Prisoner) == Turn && !bInAir && Thrown < DartsATurn)
	{
		Land(Prisoner, FVector2D(Right, Up));
	}
}

void ADartBoard::Land(ACH_Prisoner* Prisoner, const FVector2D& At)
{
	bInAir = false;
	const int32 Me = IndexOf(Prisoner);
	if (Me == INDEX_NONE || Me != Turn)
	{
		return; // he left while it flew
	}
	const RYDart::FHit Hit = RYDart::Score(At.X, At.Y, BoardScale);
	FRYDartPlayer& Mine = Players[Me];
	if (Hit.Ring != RYDart::ERing::Miss)
	{
		FRYDartStuck& Dart = Darts.AddDefaulted_GetRef();
		Dart.At = At;
		Dart.Player = static_cast<uint8>(Me);
	}
	++Thrown;
	const int32 Left = Mine.Left - Hit.Points;
	LastLine = Hit.Ring == RYDart::ERing::Miss ? FString::Printf(TEXT("%s: Iska"), *Mine.Name) : FString::Printf(TEXT("%s: %s (%d)"), *Mine.Name, *RYDart::Words(Hit), Hit.Points);

	bool bTurnOver = Thrown >= DartsATurn;
	bool bWon = false;
	if (Left < 0)
	{
		Mine.Left = TurnBegan; // too much: the whole turn counts for nothing
		LastLine = FString::Printf(TEXT("%s: Fazla geldi, %d kaldı"), *Mine.Name, TurnBegan);
		bTurnOver = true;
	}
	else
	{
		Mine.Left = Left;
		if (Left == 0)
		{
			bWon = bTurnOver = true;
			LastLine = FString::Printf(TEXT("%s kazandı!"), *Mine.Name);
			for (const FRYDartPlayer& P : Players)
			{
				DartLocal::Tell(P.Who, LastLine);
			}
		}
	}
	if (bTurnOver)
	{
		// The darts can be looked at for a moment, then they are pulled out
		Thrown = DartsATurn;
		GetWorldTimerManager().SetTimer(PullTimer, FTimerDelegate::CreateWeakLambda(this, [this, bWon]()
		{
			if (bWon)
			{
				for (FRYDartPlayer& P : Players)
				{
					P.Left = StartPoints;
				}
			}
			NextTurn();
		}), bWon ? 4.f : 1.8f, false);
	}
	OnRep_Game();
	ForceNetUpdate();
}

void ADartBoard::NextTurn()
{
	GetWorldTimerManager().ClearTimer(PullTimer);
	Darts.Reset();
	Thrown = 0;
	Turn = Players.Num() > 0 ? (Turn + 1) % Players.Num() : 0;
	TurnBegan = Players.IsValidIndex(Turn) ? Players[Turn].Left : StartPoints;
	OnRep_Game();
	ForceNetUpdate();
}

void ADartBoard::Leave(ACH_Prisoner* Prisoner)
{
	const int32 Me = Prisoner ? IndexOf(Prisoner) : Players.IndexOfByPredicate([](const FRYDartPlayer& P) { return !IsValid(P.Who); });
	if (Me == INDEX_NONE)
	{
		return;
	}
	Players.RemoveAt(Me);
	if (Players.Num() == 0)
	{
		GetWorldTimerManager().ClearTimer(PullTimer);
		Turn = Thrown = 0; // the last darts stay in the board
		LastLine.Reset();
		bInAir = false;
		OnRep_Game();
		ForceNetUpdate();
		return;
	}
	if (Me < Turn)
	{
		--Turn;
	}
	else if (Me == Turn)
	{
		Turn = Me - 1; // the one after him is next
		bInAir = false;
		NextTurn();
		return;
	}
	OnRep_Game();
	ForceNetUpdate();
}

void ADartBoard::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	Leave(PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr);
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

void ADartBoard::Multicast_Throw_Implementation(FVector_NetQuantize From, FVector2D To)
{
	FlyBegan = GetWorld()->GetTimeSeconds();
	FlyFrom = From;
	FlyTo = To;
}

void ADartBoard::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority())
	{
		for (const FRYDartPlayer& P : Players)
		{
			const URYTactileComponent* Tactile = IsValid(P.Who) ? P.Who->GetTactileComponent() : nullptr;
			if (!Tactile || Tactile->GetActiveStation() != this)
			{
				Leave(IsValid(P.Who) ? P.Who.Get() : nullptr); // his session ended without telling: he left the game
				break;
			}
		}
	}
	ShowHand();
	const double Age = GetWorld()->GetTimeSeconds() - FlyBegan;
	const bool bFlies = Age < FlightSeconds;
	if (bFlies)
	{
		const float T = static_cast<float>(Age / FlightSeconds);
		const FVector End = OnFace(FlyTo);
		const float Arc = 7.f; // cm over the straight line, half way
		const FVector At = FMath::Lerp(FlyFrom, End, T) + FVector(0.0, 0.0, 4.f * Arc * T * (1.f - T));
		const FVector Ahead = End - FlyFrom + FVector(0.0, 0.0, 4.f * Arc * (1.f - 2.f * T));
		Flying->SetWorldLocationAndRotation(At, FRotationMatrix::MakeFromX(-Ahead).Rotator()); // its +X goes from the point to the flights
	}
	else if (Flying->IsVisible() && RYDart::Score(FlyTo.X, FlyTo.Y, BoardScale).Ring == RYDart::ERing::Miss)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, OnFace(FlyTo), 0.5f, 0.8f); // the wall
	}
	else if (Flying->IsVisible())
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, OnFace(FlyTo), 0.45f, 1.7f); // sisal
	}
	if (Flying->IsVisible() != bFlies)
	{
		Flying->SetVisibility(bFlies);
	}
}

void ADartBoard::ShowHand()
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ACH_Prisoner* Prisoner = PC && PC->IsLocalController() ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const int32 Me = Prisoner && !Prisoner->IsThirdPerson() ? IndexOf(Prisoner) : INDEX_NONE;
	UCameraComponent* Eyes = nullptr;
	if (Me != INDEX_NONE && Me == Turn && Thrown < DartsATurn && GetWorld()->GetTimeSeconds() - FlyBegan > FlightSeconds + 0.15)
	{
		TInlineComponentArray<UCameraComponent*> Cameras(Prisoner);
		UCameraComponent* const* Found = Cameras.FindByPredicate([](const UCameraComponent* C) { return C->GetFName() == TEXT("FirstPersonCamera"); });
		Eyes = Found ? *Found : nullptr;
	}
	if (InHand->IsVisible() != (Eyes != nullptr))
	{
		InHand->SetVisibility(Eyes != nullptr);
		if (UMaterialInstanceDynamic* Flight = Eyes && InHand->GetNumMaterials() > DartLocal::FlightSlot ? InHand->CreateDynamicMaterialInstance(DartLocal::FlightSlot) : nullptr)
		{
			Flight->SetVectorParameterValue(TEXT("Tint"), DartLocal::Flights[Me % MaxPlayers]);
		}
	}
	if (!Eyes)
	{
		return;
	}
	const float Drawn = LocalDrawBegan >= 0.0 ? FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - LocalDrawBegan) / DrawSeconds, 0.f, 1.f) : 0.f;
	const FTransform Dart(HandTurn, HandAt - FVector(DrawBack * Drawn, 0.0, 0.0));
	InHand->SetWorldTransform(Dart * Eyes->GetComponentTransform());
	if (URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands())
	{
		const FQuat Lie = FRotationMatrix::MakeFromZX(Dart.GetUnitAxis(EAxis::X), FVector::UpVector).ToQuat();
		Hands->HoldSmall(FRYHandRig::Right, ERYHandPose::Pinch, FTransform(Lie * FingerTurn.Quaternion(), Dart.TransformPosition(FVector(FingersBehind, 0.0, 0.0))), true);
	}
}

void ADartBoard::OnRep_Game()
{
	Refresh();
}

void ADartBoard::Refresh()
{
	for (int32 i = 0; i < Stuck.Num(); ++i)
	{
		const bool bShow = Darts.IsValidIndex(i);
		Stuck[i]->SetVisibility(bShow);
		if (bShow)
		{
			Stuck[i]->SetWorldTransform(DartPose(Darts[i].At));
			UMaterialInstanceDynamic* Flight = Cast<UMaterialInstanceDynamic>(Stuck[i]->GetMaterial(DartLocal::FlightSlot));
			Flight = Flight || Stuck[i]->GetNumMaterials() <= DartLocal::FlightSlot ? Flight : Stuck[i]->CreateDynamicMaterialInstance(DartLocal::FlightSlot);
			if (Flight)
			{
				Flight->SetVectorParameterValue(TEXT("Tint"), DartLocal::Flights[Darts[i].Player % MaxPlayers]);
			}
		}
	}
	FString Written;
	for (int32 i = 0; i < Players.Num(); ++i)
	{
		Written += FString::Printf(TEXT("%s%3d  %s<br>"), i == Turn ? TEXT("> ") : TEXT("   "), Players[i].Left, *Players[i].Name.Left(8)); // the corner of the cell is near
	}
	Slate->SetText(FText::FromString(Written));
}

FString ADartBoard::GetScoreText() const
{
	FString Out;
	for (const FRYDartPlayer& P : Players)
	{
		Out += (Out.IsEmpty() ? TEXT("") : TEXT(" | ")) + FString::Printf(TEXT("%s %d"), *P.Name, P.Left);
	}
	return Out;
}

// =====================================================================================================================
// His own machine
// =====================================================================================================================

void ADartBoard::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	LocalDrawBegan = -1.0;
}

void ADartBoard::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (Action == ERYTactileAction::Press)
	{
		LocalDrawBegan = GetWorld()->GetTimeSeconds();
	}
	else if (Action == ERYTactileAction::Release)
	{
		LocalDrawBegan = -1.0;
	}
}

void ADartBoard::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	LocalDrawBegan = -1.0;
}

bool ADartBoard::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	OutPlace = OnFace(FVector2D(0.0, -20.0), 4.f);
	return true;
}

FText ADartBoard::GetInteractPrompt_Implementation() const
{
	return Players.Num() >= MaxPlayers ? FText::FromString(TEXT("Dart Dolu")) : RYUseKeys::Line(ERYUse::Use, Players.Num() > 0 ? TEXT("Darta Katıl") : TEXT("Dart Oyna"));
}

bool ADartBoard::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const int32 Me = IndexOf(Local);
	if (Me == INDEX_NONE || !Players.IsValidIndex(Turn))
	{
		return false;
	}
	Out.Title = INVTEXT("DART");
	Out.bPanelAside = true;
	Out.Subtitle = FText::FromString(FString::Printf(TEXT("%d puandan tam sıfıra in.\nKalan: %d"), StartPoints, Players[Me].Left));
	const bool bMine = Me == Turn;
	const bool bTooNear = GetActorTransform().InverseTransformPositionNoScale(Local->GetActorLocation()).X < ThrowLine;
	if (bMine && bTooNear)
	{
		Out.Status = INVTEXT("Yerdeki çizginin gerisine geç");
		Out.StatusTone = ERYTactileHudTone::Warn;
	}
	else if (!LastLine.IsEmpty() && Thrown > 0)
	{
		Out.Status = FText::FromString(LastLine);
	}
	else
	{
		Out.Status = bMine ? INVTEXT("Sıra sende") : FText::FromString(FString::Printf(TEXT("Sıra: %s"), *Players[Turn].Name));
	}
	if (bMine)
	{
		Out.TallyDone = Thrown;
		Out.TallyOf = DartsATurn;
		if (LocalDrawBegan >= 0.0)
		{
			FRYTactileHudMeter& Meter = Out.Meters.AddDefaulted_GetRef();
			Meter.Label = INVTEXT("Güç");
			Meter.Value = FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - LocalDrawBegan) / DrawSeconds, 0.f, 1.f);
			Meter.ZoneMin = GoodDraw - DrawSlack;
			Meter.ZoneMax = GoodDraw + DrawSlack;
			Meter.Tone = FMath::Abs(Meter.Value - GoodDraw) <= DrawSlack ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		}
		Out.Controls.Add(FRYTactileHudControl(RYMouse::Left(), INVTEXT("Basılı tut, yeşilde bırak"), !bTooNear));
	}
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Bırak")));
	return true;
}
