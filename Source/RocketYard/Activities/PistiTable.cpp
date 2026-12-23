#include "Activities/PistiTable.h"

#include "Animation/AnimSequence.h"
#include "Animation/RYRagdoll.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Misc/Guid.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

// The dorm's floor is 1.6 cm above the cellblock's origin; cell 3 begins 40 cm before the middle of the house
const FVector APistiTable::HouseSpot(145.f, -305.f, 1.6f);

namespace
{
	constexpr float TableTop = 58.f;        // the felt of SM_Dorm_CardTable
	constexpr float CardStep = 0.055f;      // from one card of a pile to the next
	constexpr float CardThick = 0.05f;
	constexpr float StoolOut = 60.f;        // from the middle of the table: somebody sits on it
	constexpr float StoolIn = 41.f;         // pushed under the table: nobody does
	const FVector StoolBoxHalf(18.f, 18.f, 16.f);
	const FVector SeatEye(-4.f, 0.f, 118.f); // from the stool's place on the floor; a little behind the real eyes, so that hand and pile fit

	// The own hand, seen from the seated eye: the pile stays free above it
	constexpr float OwnFanPitch = -59.f;
	constexpr float OwnFanDistance = 40.f;
	constexpr float OwnFanRadius = 26.f;
	constexpr float OwnFanStep = 12.f;
	// The others' hands: in the left hand of Anim_Prisoner_V3_Sit_Cards (from the stool's place on the floor)
	const FVector BodyFanCentre(23.5f, -5.f, 84.5f);
	constexpr float BodyFanPitch = -40.f;
	constexpr float BodyFanRadius = 11.f;
	constexpr float BodyFanStep = 14.f;

	constexpr double GatherTime = 0.45;
	constexpr double ShuffleTime = 1.25;
	constexpr double DealGap = 0.065;
	constexpr double CardTime = 0.30;
	constexpr double PistiCardTime = 0.24;
	constexpr double LookTime = 0.45;       // a card that takes lies there for a moment first
	constexpr double TakeTime = 0.36;

	/** The same small disorder on every machine */
	float Messy(int32 Seed, int32 Salt)
	{
		return FRandomStream(Seed * 7919 + Salt * 104729 + 17).FRandRange(-1.f, 1.f);
	}

	FString SitterName(const ACH_Prisoner* Prisoner)
	{
		const APlayerState* PS = Prisoner ? Prisoner->GetPlayerState() : nullptr;
		const FString Name = PS ? PS->GetPlayerName() : FString();
		return Name.IsEmpty() ? FString(TEXT("Rakip")) : Name;
	}

	template <typename T>
	T* LoadCardAsset(const TCHAR* Path)
	{
		return LoadObject<T>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
}

APistiTable::APistiTable()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = true;
	SetNetUpdateFrequency(10.f);

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	Root->SetMobility(EComponentMobility::Movable);

	TableMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TableMesh"));
	TableMesh->SetupAttachment(Root);
	TableMesh->SetCollisionProfileName(TEXT("BlockAll"));
	TableMesh->SetStaticMesh(LoadCardAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_CardTable.SM_Dorm_CardTable")));

	UStaticMesh* Stool = LoadCardAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_CardStool.SM_Dorm_CardStool"));
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const FTransform Frame = SeatFrame(i);
		USceneComponent* Seat = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("Seat%d"), i));
		Seat->SetupAttachment(Root);
		Seat->SetRelativeLocationAndRotation(Frame.TransformPosition(FVector(-StoolOut, 0.f, 0.f)), Frame.GetRotation());
		SeatPoints.Add(Seat);

		UStaticMeshComponent* Mesh = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Stool%d"), i));
		Mesh->SetupAttachment(Root);
		Mesh->SetStaticMesh(Stool);
		Mesh->SetRelativeLocationAndRotation(Frame.TransformPosition(FVector(-StoolIn, 0.f, 0.f)), Frame.GetRotation());
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->SetCullDistance(4000.f);
		Stools.Add(Mesh);

		UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(*FString::Printf(TEXT("StoolBox%d"), i));
		Box->SetupAttachment(Mesh);
		Box->SetRelativeLocation(FVector(0.f, 0.f, StoolBoxHalf.Z));
		Box->SetBoxExtent(StoolBoxHalf);
		Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Box->SetCollisionResponseToAllChannels(ECR_Ignore);
		Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		Box->SetCanEverAffectNavigation(false);
		StoolBoxes.Add(Box);
	}

	CardMesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Cards"));
	CardMesh->SetupAttachment(Root);
	CardMesh->SetStaticMesh(LoadCardAsset<UStaticMesh>(TEXT("/Game/Art/Props/Cards/SM_PlayingCard.SM_PlayingCard")));
	CardMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CardMesh->SetCanEverAffectNavigation(false);
	CardMesh->SetNumCustomDataFloats(2);
	CardMesh->SetCullDistances(1500, 2000);
	CardMesh->bDisableCollision = true;

	auto AddSound = [](TArray<TObjectPtr<USoundBase>>& To, const TCHAR* Path)
	{
		if (USoundBase* Sound = LoadCardAsset<USoundBase>(Path))
		{
			To.Add(Sound);
		}
	};
	AddSound(PlaySounds, TEXT("/Game/Audio/Cards/SFX_Card_Play_01.SFX_Card_Play_01"));
	AddSound(PlaySounds, TEXT("/Game/Audio/Cards/SFX_Card_Play_02.SFX_Card_Play_02"));
	AddSound(PlaySounds, TEXT("/Game/Audio/Cards/SFX_Card_Play_03.SFX_Card_Play_03"));
	AddSound(DealSounds, TEXT("/Game/Audio/Cards/SFX_Card_Deal_01.SFX_Card_Deal_01"));
	AddSound(DealSounds, TEXT("/Game/Audio/Cards/SFX_Card_Deal_02.SFX_Card_Deal_02"));
	ShuffleSound = LoadCardAsset<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Shuffle.SFX_Card_Shuffle"));
	TakeSound = LoadCardAsset<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Take.SFX_Card_Take"));
	PistiSound = LoadCardAsset<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Pisti.SFX_Card_Pisti"));
	PlayAnim = LoadCardAsset<UAnimSequence>(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Sit_Cards_Play.Anim_Prisoner_V3_Sit_Cards_Play"));
}

void APistiTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(APistiTable, Shown);
	DOREPLIFETIME(APistiTable, Sitters);
}

FTransform APistiTable::SeatFrame(int32 Seat)
{
	// Stool 1 stands to the right of stool 0: the turn goes round to the right, as it is played
	return FTransform(FRotator(0.f, -90.f * Seat, 0.f));
}

FVector APistiTable::GetSeatEye()
{
	return SeatEye;
}

APistiTable* APistiTable::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<APistiTable>(Seat->GetOwner()) : nullptr;
}

int32 APistiTable::SeatOf(const ACH_Prisoner* Prisoner) const
{
	USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? SeatPoints.IndexOfByKey(Seat) : INDEX_NONE;
}

float APistiTable::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
}

void APistiTable::BeginPlay()
{
	Super::BeginPlay();
	Cards.SetNum(RYPisti::NumCards);
	TArray<FTransform> Start;
	Start.Init(FTransform::Identity, RYPisti::NumCards);
	CardMesh->ClearInstances();
	CardMesh->AddInstances(Start, false);
	SnapCards();
	UpdateStools(0.f, true);
	Seen = Shown;
	bSeenAny = true;
}

void APistiTable::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// The table alone goes away: nobody stays sitting in the air. A level that closes tears everything down itself.
	if (HasAuthority() && (EndPlayReason == EEndPlayReason::Destroyed || EndPlayReason == EEndPlayReason::RemovedFromWorld))
	{
		for (int32 i = 0; i < NumSeats; ++i)
		{
			Leave(i);
		}
	}
	Super::EndPlay(EndPlayReason);
}

// ---------------------------------------------------------------------------------------------------------------------
// Server: sitting down and getting up

FText APistiTable::GetInteractPrompt_Implementation() const
{
	if (Shown.Phase == EPistiPhase::Play)
	{
		return FText::FromString(TEXT("Oyun Sürüyor"));
	}
	return NumSeated() >= NumSeats ? FText::FromString(TEXT("Masa Dolu")) : RYUseKeys::Line(ERYUse::Ride, TEXT("Pişti Masasına Otur"));
}

int32 APistiTable::NumSeated() const
{
	int32 Num = 0;
	for (const TObjectPtr<ACH_Prisoner>& Sitter : Sitters)
	{
		Num += Sitter != nullptr;
	}
	return Num;
}

void APistiTable::Tell(int32 Seat, const FString& Message) const
{
	if (APC_PrisonerController* Player = SeatPlayer[Seat].Get())
	{
		Player->Client_ShowStatusMessage(FText::FromString(Message), ENotifySeverity::Info);
	}
}

void APistiTable::Interact_Implementation(AController* Interactor)
{
	// Who: the server, for the pawn of the controller that pressed the key. How far: the server's own trace found the table,
	// and the distance again below. How often: a seated or busy prisoner gets no further than the checks.
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || Prisoner->IsTased() || Prisoner->IsSeated()
		|| FVector::Dist2D(Prisoner->GetActorLocation(), GetActorLocation()) > TactileRange())
	{
		return;
	}
	auto Say = [Player](const TCHAR* Words) { Player->Client_ShowStatusMessage(FText::FromString(Words), ENotifySeverity::Info); };
	if (Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish())
	{
		Say(TEXT("Önce elindekini bırak."));
		return;
	}
	const URYTactileComponent* Tactile = Prisoner->GetTactileComponent();
	if (!Tactile || Tactile->GetActiveStation())
	{
		return;
	}
	VacateLost();
	if (Shown.Phase == EPistiPhase::Play)
	{
		Say(TEXT("Oyun sürüyor. El bitince oturabilirsin."));
		return;
	}
	if (!SitDown(Prisoner, Player))
	{
		Say(NumSeated() >= NumSeats ? TEXT("Masa dolu.") : TEXT("Taburenin yerinde biri duruyor."));
	}
}

bool APistiTable::SitDown(ACH_Prisoner* Prisoner, APC_PrisonerController* Player)
{
	// The free stool nearest to him, unless another body stands there
	const FVector At = Prisoner->GetActorLocation();
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const float Radius = Prisoner->GetCapsuleComponent() ? Prisoner->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PistiSeat), false, Prisoner);
	Params.AddIgnoredActor(this);
	auto IsTaken = [&](const FVector& Place)
	{
		// Bodies standing there; the arms and legs of the neighbours on their stools do not count
		TArray<FOverlapResult> Found;
		GetWorld()->OverlapMultiByObjectType(Found, Place + FVector(0.f, 0.f, HalfHeight), FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn),
			FCollisionShape::MakeCapsule(Radius * 0.8f, HalfHeight * 0.8f), Params);
		return Found.ContainsByPredicate([](const FOverlapResult& Hit) { return Cast<UCapsuleComponent>(Hit.GetComponent()) != nullptr; });
	};
	int32 Seat = INDEX_NONE;
	double Nearest = TNumericLimits<double>::Max();
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const FVector Place = SeatPoints[i]->GetComponentLocation();
		const double Away = FVector::DistSquared2D(At, Place);
		if (!Sitters[i] && Away < Nearest && !IsTaken(Place))
		{
			Seat = i;
			Nearest = Away;
		}
	}
	if (Seat == INDEX_NONE)
	{
		return false;
	}
	if (Prisoner->GetToolsComponent() && Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	Prisoner->SitInSeat(SeatPoints[Seat], ERYSeatPose::Cards);
	if (SeatOf(Prisoner) != Seat)
	{
		return false;
	}
	Sitters[Seat] = Prisoner;
	SeatPlayer[Seat] = Player;
	bAway[Seat] = false;
	// Other players round the table: their count starts again, and the last result goes away
	Shown.Total[0] = Shown.Total[1] = 0;
	if (Shown.Phase == EPistiPhase::Result)
	{
		EndDeck();
	}
	if (!Prisoner->GetTactileComponent()->ServerBeginSession(this))
	{
		Leave(Seat);
		return false;
	}
	if (!GetWorldTimerManager().IsTimerActive(WatchTimer))
	{
		GetWorldTimerManager().SetTimer(WatchTimer, this, &APistiTable::VacateLost, 0.5f, true);
	}
	OnRep_Sitters();
	ForceNetUpdate();
	return true;
}

void APistiTable::Leave(int32 Seat)
{
	if (!HasAuthority() || Seat < 0 || Seat >= NumSeats || (!Sitters[Seat] && SeatPlayer[Seat].IsExplicitlyNull()))
	{
		return;
	}
	ACH_Prisoner* Prisoner = Sitters[Seat];
	const FString Name = SitterName(Prisoner);
	const bool bPlayed = Shown.Phase == EPistiPhase::Play && (Shown.Seats & (1 << Seat));
	// Out of the books first: ending the session below comes back here
	Sitters[Seat] = nullptr;
	SeatPlayer[Seat].Reset();
	bAway[Seat] = false;
	Shown.Total[0] = Shown.Total[1] = 0;
	if (bPlayed || Shown.Phase == EPistiPhase::Result)
	{
		EndDeck();
	}
	if (bPlayed)
	{
		for (int32 i = 0; i < NumSeats; ++i)
		{
			Tell(i, FString::Printf(TEXT("%s masadan kalktı, el bozuldu."), *Name));
		}
	}
	if (IsValid(Prisoner))
	{
		if (URYTactileComponent* Tactile = Prisoner->GetTactileComponent(); Tactile && Tactile->GetActiveStation() == this)
		{
			Tactile->ServerEndSession(ERYTactileEndReason::Finished);
		}
		StandUp(Prisoner, Seat);
	}
	if (NumSeated() == 0)
	{
		GetWorldTimerManager().ClearTimer(WatchTimer);
	}
	OnRep_Sitters();
	ForceNetUpdate();
}

void APistiTable::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (PC && SeatPlayer[i].Get(true) == PC)
		{
			Leave(i);
		}
	}
	VacateLost(); // the controller may be gone before the session ends
}

void APistiTable::VacateLost()
{
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const ACH_Prisoner* Prisoner = Sitters[i];
		if (!Prisoner && SeatPlayer[i].IsExplicitlyNull())
		{
			continue;
		}
		const URYTactileComponent* Tactile = IsValid(Prisoner) ? Prisoner->GetTactileComponent() : nullptr;
		if (!Tactile || Tactile->GetActiveStation() != this || SeatOf(Prisoner) != i || !Prisoner->GetController() || Prisoner->IsTased())
		{
			Leave(i);
		}
	}
}

void APistiTable::StandUp(ACH_Prisoner* Prisoner, int32 Seat) const
{
	UWorld* World = GetWorld();
	if (!World || SeatOf(Prisoner) != Seat)
	{
		return;
	}
	Prisoner->LeaveSeat();
	if (Prisoner->IsTased() || RYRagdoll::IsActive(Prisoner))
	{
		return; // his own recovery puts him back on his feet
	}
	// Behind the stool, beside it, further round: where a standing body fits and no wall is in between
	static const FVector2D Spots[] = { { -52.f, 0.f }, { 0.f, 72.f }, { 0.f, -72.f }, { -45.f, 60.f }, { -45.f, -60.f }, { -80.f, 0.f }, { -20.f, 105.f }, { -20.f, -105.f } };
	const FTransform At = SeatPoints[Seat]->GetComponentTransform();
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const UCapsuleComponent* Capsule = Prisoner->GetCapsuleComponent();
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule ? Capsule->GetScaledCapsuleRadius() : 34.f, HalfHeight);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PistiStandUp), false, Prisoner);
	const FRotator Face(0.f, At.Rotator().Yaw, 0.f);
	FVector Best = At.TransformPosition(FVector(0.f, 0.f, HalfHeight + 40.f)); // everything is full: on the stool
	for (const FVector2D& Spot : Spots)
	{
		const FVector Over = At.TransformPosition(FVector(Spot.X, Spot.Y, HalfHeight));
		FHitResult Ground, Wall;
		if (!World->LineTraceSingleByChannel(Ground, Over, Over - FVector(0.f, 0.f, HalfHeight + 40.f), ECC_Pawn, Params) || Ground.bStartPenetrating
			|| Ground.ImpactNormal.Z < 0.7f)
		{
			continue;
		}
		const FVector Loc = Ground.ImpactPoint + FVector(0.f, 0.f, HalfHeight + 3.f);
		if (World->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params)
			|| World->LineTraceSingleByObjectType(Wall, At.TransformPosition(FVector(0.f, 0.f, 112.f)), FVector(Loc.X, Loc.Y, At.GetLocation().Z + 112.f),
				FCollisionObjectQueryParams(ECC_WorldStatic), Params))
		{
			continue;
		}
		Best = Loc;
		break;
	}
	Prisoner->TeleportTo(Best, Face, false, true);
	if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	if (APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()))
	{
		PC->SetControlRotation(Face);
		PC->ClientSetRotation(Face, true);
	}
	Prisoner->ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------------------
// Server: the game

void APistiTable::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	// Who, how far and how often: checked by the tactile component before this. Here: is it his turn, and does he hold that card
	const int32 Seat = SeatOf(PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr);
	if (Seat == INDEX_NONE || SeatPlayer[Seat].Get() != PC || ServerNow() < Shown.ReadyAt - 0.1f)
	{
		return;
	}
	if (Choice == DealChoice)
	{
		if (Shown.Phase != EPistiPhase::Play)
		{
			Deal(Seat);
		}
	}
	else if (Shown.Phase == EPistiPhase::Play && Seat == Shown.Turn && Choice >= 0 && Choice < RYPisti::NumCards)
	{
		PlayCard(Seat, static_cast<uint8>(Choice), false);
	}
}

bool APistiTable::Deal(int32 Seat)
{
	VacateLost();
	TArray<int32> Now;
	uint8 Mask = 0;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (Sitters[i])
		{
			Now.Add(i);
			Mask |= 1 << i;
		}
	}
	if (Now.Num() != 2 && Now.Num() != 4)
	{
		return false;
	}
	// The dealer goes round with every deck; whoever sits to his right begins
	int32 Dealer = Now.IndexOfByKey(Seat);
	if (Shown.Phase == EPistiPhase::Result && Shown.Seats == Mask && Now.Contains(Shown.Dealer))
	{
		Dealer = (Now.IndexOfByKey(static_cast<int32>(Shown.Dealer)) + 1) % Now.Num();
	}
	// Real random bits: from a seeded stream a cheater could work the whole deck out of his own four cards
	auto Random = []() -> uint32
	{
		const FGuid Bits = FGuid::NewGuid();
		return Bits.A ^ Bits.D; // the parts of a GUID without fixed bits
	};
	if (!Rules.Start(Now.Num(), (Dealer + 1) % Now.Num(), Random))
	{
		return false;
	}
	Order = Now;
	Shown.Phase = EPistiPhase::Play;
	Shown.Seats = Mask;
	Shown.Dealer = static_cast<uint8>(Now[Dealer]);
	++Shown.Game;
	Shown.Points[0] = Shown.Points[1] = 0;
	Shown.MoveCard = RYPisti::Closed;
	Shown.MoveTake = 0;
	Publish();
	return true;
}

void APistiTable::PlayCard(int32 Seat, uint8 Card, bool bByServer)
{
	ERYPistiTake Take = ERYPistiTake::None;
	if (!Rules.Play(PlayerOfSeat(Seat), Card, Take))
	{
		return;
	}
	bAway[Seat] = bByServer;
	++Shown.Move;
	Shown.MoveSeat = static_cast<uint8>(Seat);
	Shown.MoveCard = Card;
	Shown.MoveTake = static_cast<uint8>(Take);
	Rules.DealIfNeeded();
	if (Rules.IsOver())
	{
		Shown.Phase = EPistiPhase::Result;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			Shown.Points[Side] = static_cast<int16>(Rules.GetPoints(Side));
			Shown.Total[Side] += Shown.Points[Side];
		}
	}
	Publish();
}

void APistiTable::OnTurnTimeout()
{
	// Nobody can hold the table up: the server plays for whoever does not
	VacateLost();
	if (Shown.Phase == EPistiPhase::Play && Order.IsValidIndex(Rules.GetTurn()))
	{
		PlayCard(Order[Rules.GetTurn()], Rules.PickFor(Rules.GetTurn()), true);
	}
}

void APistiTable::EndDeck()
{
	Rules = FRYPistiGame();
	Order.Reset();
	Shown.Phase = EPistiPhase::Open;
	Shown.Seats = 0;
	Shown.Points[0] = Shown.Points[1] = 0;
	Shown.MoveCard = RYPisti::Closed;
	Publish();
}

void APistiTable::Publish()
{
	FTimerManager& Timers = GetWorldTimerManager();
	Timers.ClearTimer(TurnTimer);
	const bool bDeck = Rules.GetPlayers() > 0;
	Shown.Stock = static_cast<uint8>(bDeck ? Rules.GetStock() : RYPisti::NumCards);
	Shown.Deals = static_cast<uint8>(Rules.GetDeals());
	Shown.Turn = static_cast<uint8>(bDeck ? Order[Rules.GetTurn()] : 0);
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const int32 Player = PlayerOfSeat(i);
		Shown.InHand[i] = static_cast<uint8>(Player != INDEX_NONE ? Rules.GetHand(Player).Num() : 0);
	}
	Shown.Pile = Rules.GetPile();
	for (int32 i = 0; i < Rules.GetClosed(); ++i)
	{
		Shown.Pile[i] = RYPisti::Closed;
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Shown.Taken[Side] = static_cast<uint8>(Rules.GetTaken(Side).Num());
		Shown.Pistis[Side] = static_cast<uint8>(Rules.GetPistis(Side) + Rules.GetJackPistis(Side));
	}
	SendHands();

	// The steps the cards take on the screens also say how long the table is busy with them
	OnRep_Shown();
	const float Busy = static_cast<float>(FMath::Max(0.0, StepsEnd - GetWorld()->GetTimeSeconds()));
	Shown.ReadyAt = ServerNow() + Busy;
	Shown.TurnEnd = 0.f;
	if (Shown.Phase == EPistiPhase::Play)
	{
		const float Time = bAway[Shown.Turn] ? AwayTurnSeconds : TurnSeconds;
		Shown.TurnEnd = Shown.ReadyAt + Time;
		Timers.SetTimer(TurnTimer, this, &APistiTable::OnTurnTimeout, Busy + Time + 0.4f, false);
	}
	ForceNetUpdate();
}

void APistiTable::SendHands()
{
	for (int32 i = 0; i < NumSeats; ++i)
	{
		URYTactileComponent* Tactile = IsValid(Sitters[i]) ? Sitters[i]->GetTactileComponent() : nullptr;
		if (Tactile && Tactile->GetActiveStation() == this)
		{
			const int32 Player = PlayerOfSeat(i);
			Tactile->ServerSetPrivate(Player != INDEX_NONE ? Rules.GetHand(Player) : TArray<uint8>());
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine: from one state to the next

void APistiTable::OnRep_Shown()
{
	if (Cards.Num() != RYPisti::NumCards)
	{
		return; // BeginPlay lays the cards out
	}
	if (bSeenAny)
	{
		QueueSteps(Seen);
	}
	Seen = Shown;
	WakeUp();
}

void APistiTable::OnRep_Sitters()
{
	WakeUp(); // the stools move
}

void APistiTable::WakeUp()
{
	if (HasActorBegunPlay() || IsActorBeginningPlay())
	{
		SetActorTickEnabled(true);
	}
}

void APistiTable::QueueSteps(const FPistiShown& Old)
{
	const double Now = GetWorld()->GetTimeSeconds();
	double At = FMath::Max(Now, Steps.Num() > 0 ? StepsEnd : Now);
	const auto Add = [this, &At](EStep What, uint8 Whose = 0, uint8 Card = RYPisti::Closed, ERYPistiTake Take = ERYPistiTake::None)
	{
		Steps.Add({ At, What, Whose, Card, Take });
	};
	const auto DealHands = [&](int32 First)
	{
		for (int32 Round = 0; Round < RYPisti::HandSize; ++Round)
		{
			for (int32 i = 0; i < NumSeats; ++i)
			{
				const int32 Seat = (First + i) % NumSeats;
				if (Shown.Seats & (1 << Seat))
				{
					Add(EStep::Deal, static_cast<uint8>(Seat));
					At += DealGap;
				}
			}
		}
	};

	const bool bNewDeck = Shown.Game != Old.Game;
	if (Shown.Phase == EPistiPhase::Open)
	{
		if (Old.Phase == EPistiPhase::Open && !bNewDeck)
		{
			return;
		}
		Steps.Reset();
		At = Now;
		Add(EStep::Gather);
		At += GatherTime;
	}
	else if (bNewDeck)
	{
		if (Shown.Move != Old.Move || Shown.Pile.Num() != RYPisti::HandSize)
		{
			SnapCards(); // the first cards are played already
			return;
		}
		Steps.Reset();
		At = Now;
		Add(EStep::Gather);
		At += GatherTime;
		Add(EStep::Shuffle);
		At += ShuffleTime;
		DealHands(Shown.Turn);
		for (const uint8 Card : Shown.Pile)
		{
			Add(EStep::DealTable, 0, Card);
			At += DealGap * 1.5;
		}
		At += CardTime;
	}
	else
	{
		if (Shown.Move == static_cast<uint8>(Old.Move + 1))
		{
			const ERYPistiTake Take = static_cast<ERYPistiTake>(Shown.MoveTake);
			Add(EStep::Play, Shown.MoveSeat, Shown.MoveCard, Take);
			At += Take >= ERYPistiTake::Pisti ? PistiCardTime : CardTime;
			Add(EStep::Land, Shown.MoveSeat, Shown.MoveCard, Take);
			if (Take != ERYPistiTake::None)
			{
				At += Take >= ERYPistiTake::Pisti ? LookTime * 1.8 : LookTime;
				Add(EStep::Take, static_cast<uint8>(SideOf(Shown.MoveSeat)));
				At += TakeTime;
			}
		}
		else if (Shown.Move != Old.Move)
		{
			SnapCards();
			return;
		}
		if (Shown.Deals != Old.Deals)
		{
			DealHands(Shown.Turn);
			At += CardTime;
		}
		if (Shown.Phase == EPistiPhase::Result && Old.Phase != EPistiPhase::Result)
		{
			At += LookTime;
			Add(EStep::Sweep);
			At += TakeTime;
		}
	}
	Add(EStep::Done);
	StepsEnd = At;
}

TArray<int32>& APistiTable::Zone(EZone Which, int32 Whose)
{
	switch (Which)
	{
	case EZone::Hand:  return HandZone[Whose & 3];
	case EZone::Pile:  return PileZone;
	case EZone::Taken: return TakenZone[Whose & 1];
	default:           return StockZone;
	}
}

void APistiTable::MoveCard(int32 Index, EZone To, int32 Whose, float Seconds, float Arc)
{
	FCard& Card = Cards[Index];
	Zone(Card.Zone, Card.Whose).RemoveSingle(Index);
	Card.Zone = To;
	Card.Whose = static_cast<uint8>(Whose);
	Zone(To, Whose).Add(Index);
	Card.From = Card.Now;
	Card.Start = GetWorld()->GetTimeSeconds();
	Card.Seconds = Seconds;
	Card.Arc = Arc;
}

void APistiTable::DoStep(const FStep& Step)
{
	const FVector Middle(0.f, 0.f, TableTop + 1.f);
	auto OneOf = [](const TArray<TObjectPtr<USoundBase>>& From) -> USoundBase* { return From.Num() > 0 ? From[FMath::RandRange(0, From.Num() - 1)].Get() : nullptr; };
	switch (Step.What)
	{
	case EStep::Gather:
	{
		for (int32 i = 0; i < Cards.Num(); ++i)
		{
			if (Cards[i].Zone != EZone::Stock)
			{
				MoveCard(i, EZone::Stock, 0, static_cast<float>(GatherTime) * 0.8f, 4.f);
			}
			else
			{
				MoveCard(i, EZone::Stock, 0, static_cast<float>(GatherTime) * 0.8f, 1.f); // the deck goes to its new corner
			}
			Cards[i].Id = RYPisti::Closed;
		}
		SentCard = RYPisti::Closed;
		PistiTime = -10.0;
		PlaySoundAt(TakeSound, Middle, 0.6f);
		break;
	}
	case EStep::Shuffle:
		ShuffleStart = GetWorld()->GetTimeSeconds();
		PlaySoundAt(ShuffleSound, CornerSpot(StockCorner()).GetLocation(), 0.8f);
		break;
	case EStep::Deal:
	case EStep::DealTable:
		if (StockZone.Num() > 0)
		{
			const int32 Index = StockZone.Last();
			const bool bTable = Step.What == EStep::DealTable;
			Cards[Index].Id = Step.Card;
			PlaySoundAt(OneOf(DealSounds), Cards[Index].Now.GetLocation(), 0.45f);
			MoveCard(Index, bTable ? EZone::Pile : EZone::Hand, Step.Whose, static_cast<float>(CardTime), bTable ? 4.f : 8.f);
		}
		break;
	case EStep::Play:
	{
		TArray<int32>& Hand = HandZone[Step.Whose & 3];
		if (Hand.Num() == 0)
		{
			break; // CardsMatch puts it right
		}
		int32 Index = Hand[Hand.Num() / 2];
		if (const int32* Own = Hand.FindByPredicate([this, &Step](int32 i) { return Cards[i].Id == Step.Card; }))
		{
			Index = *Own;
		}
		const bool bPisti = Step.Take >= ERYPistiTake::Pisti;
		Cards[Index].Id = Step.Card;
		Cards[Index].Glow = 0.f;
		if (Pointed == Index)
		{
			Pointed = INDEX_NONE;
		}
		MoveCard(Index, EZone::Pile, 0, static_cast<float>(bPisti ? PistiCardTime : CardTime), bPisti ? 20.f : 7.f);
		if (Step.Whose == LocalSeat && LocalPlayer())
		{
			SentCard = RYPisti::Closed;
			if (URYFirstPersonHands* Hands = LocalPlayer()->GetFirstPersonHands())
			{
				Hands->PlayGesture(ERYHandGesture::Push, GetActorTransform().TransformPosition(Middle));
			}
		}
		else if (ACH_Prisoner* Who = Sitters[Step.Whose & 3])
		{
			Who->PlayOneShot(PlayAnim);
		}
		break;
	}
	case EStep::Land:
	{
		const bool bPisti = Step.Take >= ERYPistiTake::Pisti;
		PlaySoundAt(bPisti && PistiSound ? PistiSound.Get() : OneOf(PlaySounds), Middle, bPisti ? 1.f : 0.7f);
		if (bPisti)
		{
			PistiTime = GetWorld()->GetTimeSeconds();
			PistiSide = SideOf(Step.Whose);
			if (ACH_Prisoner* Me = LocalPlayer())
			{
				URYTactileFX::CameraKick(Me, FVector(0.f, 0.f, -0.8f), FRotator(-0.7f, 0.f, 0.f));
			}
		}
		break;
	}
	case EStep::Take:
	case EStep::Sweep:
	{
		// The last cards go to whoever took last: the side that has more in the state than on the table
		int32 Side = Step.Whose & 1;
		if (Step.What == EStep::Sweep)
		{
			Side = Shown.Taken[0] > TakenZone[0].Num() ? 0 : 1;
			if (Shown.Taken[Side] <= TakenZone[Side].Num())
			{
				break; // nobody ever took
			}
		}
		if (PileZone.Num() > 0)
		{
			PlaySoundAt(TakeSound, Middle, 0.8f);
			const TArray<int32> All = PileZone;
			for (const int32 Index : All)
			{
				MoveCard(Index, EZone::Taken, Side, static_cast<float>(TakeTime), 5.f);
			}
		}
		break;
	}
	case EStep::Done:
		if (!CardsMatch())
		{
			SnapCards();
		}
		break;
	}
}

bool APistiTable::CardsMatch() const
{
	bool bMatch = StockZone.Num() == Shown.Stock && PileZone.Num() == Shown.Pile.Num() && TakenZone[0].Num() == Shown.Taken[0] && TakenZone[1].Num() == Shown.Taken[1];
	for (int32 i = 0; i < NumSeats; ++i)
	{
		bMatch &= HandZone[i].Num() == Shown.InHand[i];
	}
	for (int32 i = 0; bMatch && i < PileZone.Num(); ++i)
	{
		bMatch = Cards[PileZone[i]].Id == Shown.Pile[i];
	}
	return bMatch;
}

void APistiTable::SnapCards()
{
	Steps.Reset();
	StepsEnd = GetWorld()->GetTimeSeconds();
	StockZone.Reset();
	PileZone.Reset();
	for (TArray<int32>& Z : HandZone) { Z.Reset(); }
	for (TArray<int32>& Z : TakenZone) { Z.Reset(); }
	int32 Next = 0;
	auto Put = [this, &Next](EZone To, int32 Whose, int32 Num, const TArray<uint8>* Ids)
	{
		for (int32 i = 0; i < Num && Next < Cards.Num(); ++i, ++Next)
		{
			FCard& Card = Cards[Next];
			Card.Zone = To;
			Card.Whose = static_cast<uint8>(Whose);
			Card.Id = Ids ? (*Ids)[i] : RYPisti::Closed;
			Card.Seconds = 0.f;
			Zone(To, Whose).Add(Next);
		}
	};
	Put(EZone::Pile, 0, Shown.Pile.Num(), &Shown.Pile);
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Put(EZone::Hand, i, Shown.InHand[i], nullptr);
	}
	Put(EZone::Taken, 0, Shown.Taken[0], nullptr);
	Put(EZone::Taken, 1, Shown.Taken[1], nullptr);
	Put(EZone::Stock, 0, Cards.Num() - Next, nullptr);
	Pointed = INDEX_NONE;
	SyncOwnHand();
	UpdateCards(0.f, true);
	WakeUp();
}

void APistiTable::SyncOwnHand()
{
	const ACH_Prisoner* Me = LocalPlayer();
	const URYTactileComponent* Tactile = Me ? Me->GetTactileComponent() : nullptr;
	if (!Tactile || LocalSeat == INDEX_NONE)
	{
		return;
	}
	const TArray<uint8>& Hand = Tactile->GetStationPrivate();
	const TArray<int32>& Lying = HandZone[LocalSeat];
	if (Lying.Num() > Hand.Num() || Lying.Num() == 0)
	{
		return; // the server's list is ahead of the cards: the card he played has not left yet
	}
	for (const int32 Index : Lying)
	{
		if (Cards[Index].Id != RYPisti::Closed && !Hand.Contains(Cards[Index].Id))
		{
			return; // that one is on its way out
		}
	}
	for (int32 i = 0; i < Lying.Num(); ++i)
	{
		Cards[Lying[i]].Id = Hand[i];
	}
}

void APistiTable::PlaySoundAt(USoundBase* Sound, const FVector& Local, float Volume) const
{
	if (Sound)
	{
		URYTactileFX::Sound(this, Sound, ERYProcSfx::None, GetActorTransform().TransformPosition(Local), Volume, FMath::FRandRange(0.95f, 1.05f));
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine: where the cards lie

int32 APistiTable::SideOf(int32 Seat) const
{
	int32 Player = 0;
	for (int32 i = 0; i < Seat; ++i)
	{
		Player += (Shown.Seats >> i) & 1;
	}
	return Player % 2;
}

int32 APistiTable::TakenCorner(int32 Side) const
{
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if ((Shown.Seats & (1 << i)) && SideOf(i) == Side)
		{
			return i;
		}
	}
	return Side;
}

int32 APistiTable::StockCorner() const
{
	// On the dealer's left, or the next corner without a side's cards
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const int32 Corner = (Shown.Dealer + 3 + NumSeats - i) % NumSeats;
		if (Corner != TakenCorner(0) && Corner != TakenCorner(1))
		{
			return Corner;
		}
	}
	return 3;
}

FTransform APistiTable::CornerSpot(int32 Corner) const
{
	return FTransform(FRotator::ZeroRotator, FVector(-20.5f, 20.5f, TableTop + 0.03f)) * SeatFrame(Corner);
}

FTransform APistiTable::FanOf(int32 Seat) const
{
	const bool bOwn = Seat == LocalSeat && LocalPlayer() && !LocalPlayer()->IsThirdPerson();
	const float Pitch = FMath::DegreesToRadians(bOwn ? OwnFanPitch : BodyFanPitch);
	const FVector Dir(FMath::Cos(Pitch), 0.f, FMath::Sin(Pitch));
	const FVector Up(-Dir.Z, 0.f, Dir.X);
	const FVector Centre = FVector(-StoolOut, 0.f, 0.f) + (bOwn ? SeatEye + Dir * OwnFanDistance : BodyFanCentre);
	return FTransform(FRotationMatrix::MakeFromXZ(Up, -Dir).ToQuat(), Centre - Up * (bOwn ? OwnFanRadius : BodyFanRadius)) * SeatFrame(Seat);
}

FTransform APistiTable::FanCard(const FTransform& Fan, int32 Place, int32 Count, bool bOwn, float Lift) const
{
	const float Angle = (Place - (Count - 1) * 0.5f) * (bOwn ? OwnFanStep : BodyFanStep);
	const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(Angle));
	const FVector Out = Turn.RotateVector(FVector((bOwn ? OwnFanRadius : BodyFanRadius) + Lift * 2.4f, 0.f, 0.f));
	// The next card to the right lies in front, so that every corner with the number stays free
	return FTransform(Turn, Out + FVector(0.f, 0.f, Place * 0.09f + Lift * 0.5f)) * Fan;
}

FTransform APistiTable::HomeOf(const FCard& Card, int32 Place, int32 Count) const
{
	const FQuat FaceDown(FVector::ForwardVector, UE_PI);
	switch (Card.Zone)
	{
	case EZone::Hand:
	{
		const bool bOwn = Card.Whose == LocalSeat && LocalPlayer() && !LocalPlayer()->IsThirdPerson();
		const bool bPointed = bOwn && Pointed != INDEX_NONE && &Card == &Cards[Pointed];
		return FanCard(FanOf(Card.Whose), Place, Count, bOwn, bPointed ? 1.f : 0.f);
	}
	case EZone::Pile:
	{
		// Upright for whoever sits here; the three closed ones look out from under the open one
		const int32 View = LocalSeat != INDEX_NONE ? LocalSeat : 0;
		const bool bClosed = Card.Id == RYPisti::Closed;
		const int32 Seed = Shown.Game * 64 + Place;
		const FVector At(Messy(Seed, 1) * 0.9f, Messy(Seed, 2) * 0.9f + (bClosed ? (Place - 3) * 2.2f : 0.f), TableTop + 0.03f + Place * CardStep);
		return FTransform(FRotator(0.f, Messy(Seed, 3) * (bClosed ? 6.f : 14.f), 0.f), At) * SeatFrame(View);
	}
	case EZone::Taken:
	{
		const int32 Seed = Card.Whose * 64 + Place;
		const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(Messy(Seed, 4) * 7.f));
		return FTransform(Turn * FaceDown, FVector(Messy(Seed, 5) * 0.4f, Messy(Seed, 6) * 0.4f, Place * CardStep + CardThick)) * CornerSpot(TakenCorner(Card.Whose));
	}
	default:
		break;
	}
	FVector At(0.f, 0.f, Place * CardStep + CardThick);
	if (Shown.Phase == EPistiPhase::Open)
	{
		return FTransform(FQuat(FVector::UpVector, 0.22f) * FaceDown, At + FVector(0.f, 0.f, TableTop + 0.03f));
	}
	// Shuffling: twice the deck falls into two halves and back into each other
	const double Shuffling = (GetWorld()->GetTimeSeconds() - ShuffleStart) / (ShuffleTime * 0.85);
	if (Shuffling >= 0.0 && Shuffling < 1.0)
	{
		const float Apart = static_cast<float>(FMath::Abs(FMath::Sin(Shuffling * UE_TWO_PI)));
		const bool bUpper = Place >= Count / 2;
		At.Y += (bUpper ? 4.6f : -4.6f) * Apart;
		At.Z -= bUpper ? Count / 2 * CardStep * Apart : 0.f;
		At.Z += Apart * 1.2f * (static_cast<float>(Place % (Count / 2 + 1)) / FMath::Max(1, Count / 2));
	}
	return FTransform(FaceDown, At) * CornerSpot(StockCorner());
}

void APistiTable::UpdateCards(float DeltaSeconds, bool bAtOnce)
{
	if (GetNetMode() == NM_DedicatedServer || CardMesh->GetInstanceCount() != Cards.Num())
	{
		return;
	}
	const double Time = GetWorld()->GetTimeSeconds();
	const float Follow = bAtOnce ? 1.f : 1.f - FMath::Exp(-16.f * DeltaSeconds);
	bool bDirty = false;
	auto Update = [&](const TArray<int32>& In)
	{
		for (int32 Place = 0; Place < In.Num(); ++Place)
		{
			const int32 Index = In[Place];
			FCard& Card = Cards[Index];
			const FTransform Home = HomeOf(Card, Place, In.Num());
			FTransform Next = Home;
			const float Way = Card.Seconds > 0.f ? static_cast<float>((Time - Card.Start) / Card.Seconds) : 1.f;
			if (!bAtOnce && Way < 1.f)
			{
				const float Ease = 1.f - FMath::Square(1.f - FMath::Max(0.f, Way));
				Next.SetLocation(FMath::Lerp(Card.From.GetLocation(), Home.GetLocation(), Ease) + FVector(0.f, 0.f, FMath::Sin(Ease * UE_PI) * Card.Arc));
				Next.SetRotation(FQuat::Slerp(Card.From.GetRotation(), Home.GetRotation(), Ease));
			}
			else
			{
				Card.Seconds = 0.f;
				if (Card.Zone == EZone::Hand && !bAtOnce) // the hand closes the gap, a card looked at comes out
				{
					Next.SetLocation(FMath::Lerp(Card.Now.GetLocation(), Home.GetLocation(), Follow));
					Next.SetRotation(FQuat::Slerp(Card.Now.GetRotation(), Home.GetRotation(), Follow));
				}
			}
			const float Glow = FMath::Lerp(Card.Glow, Index == Pointed && Card.Zone == EZone::Hand && IsMyTurn() ? 1.f : 0.f, Follow);
			Card.Glow = Glow < 0.004f ? 0.f : Glow;
			if (bAtOnce || !Next.Equals(Card.Now, 0.0005f))
			{
				Card.Now = Next;
				CardMesh->UpdateInstanceTransform(Index, Next, false, false, bAtOnce);
				bDirty = true;
			}
			if (Card.DrawnId != Card.Id)
			{
				Card.DrawnId = Card.Id;
				CardMesh->SetCustomDataValue(Index, 0, static_cast<float>(FMath::Min<int32>(Card.Id, RYPisti::NumCards)), false);
				bDirty = true;
			}
			if (FMath::Abs(Card.DrawnGlow - Card.Glow) > 0.003f)
			{
				Card.DrawnGlow = Card.Glow;
				CardMesh->SetCustomDataValue(Index, 1, Card.Glow, false);
				bDirty = true;
			}
		}
	};
	Update(StockZone);
	Update(PileZone);
	for (const TArray<int32>& Z : HandZone) { Update(Z); }
	for (const TArray<int32>& Z : TakenZone) { Update(Z); }
	if (bDirty)
	{
		CardMesh->MarkRenderStateDirty();
	}
}

bool APistiTable::UpdateStools(float DeltaSeconds, bool bAtOnce)
{
	bool bMoving = false;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const FVector Goal = SeatFrame(i).TransformPosition(FVector(Sitters[i] ? -StoolOut : -StoolIn, 0.f, 0.f));
		const FVector At = Stools[i]->GetRelativeLocation();
		if (!At.Equals(Goal, 0.01f))
		{
			const FVector Next = bAtOnce ? Goal : FMath::VInterpConstantTo(At, Goal, DeltaSeconds, 130.f);
			Stools[i]->SetRelativeLocation(Next);
			bMoving |= !Next.Equals(Goal, 0.01f);
		}
	}
	return bMoving;
}

void APistiTable::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = GetWorld()->GetTimeSeconds();
	while (Steps.Num() > 0 && Steps[0].At <= Now)
	{
		const FStep Step = Steps[0];
		Steps.RemoveAt(0);
		DoStep(Step);
	}
	SyncOwnHand();
	UpdateCards(DeltaSeconds, false);
	const bool bStools = UpdateStools(DeltaSeconds, false);

	// Still: nothing on its way and nobody of this machine sits here
	const bool bBusy = bStools || Steps.Num() > 0 || LocalPlayer() || Now < SettledAt;
	if (Steps.Num() > 0)
	{
		SettledAt = Now + 1.0; // the hands close their gaps after the last step
	}
	SetActorTickEnabled(bBusy);
}

// ---------------------------------------------------------------------------------------------------------------------
// The local player at the table

bool APistiTable::IsMyTurn() const
{
	return LocalSeat != INDEX_NONE && Shown.Phase == EPistiPhase::Play && Shown.Turn == LocalSeat && Steps.Num() == 0 && ServerNow() >= Shown.ReadyAt - 0.05f
		&& (SentCard == RYPisti::Closed || GetWorld()->GetTimeSeconds() - SentTime > 1.5);
}

void APistiTable::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	LocalSitter = Prisoner;
	LocalSeat = SeatOf(Prisoner);
	Pointed = INDEX_NONE;
	SentCard = RYPisti::Closed;
	WakeUp();
}

void APistiTable::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	LocalSitter.Reset();
	LocalSeat = INDEX_NONE;
	Pointed = INDEX_NONE;
	WakeUp();
}

void APistiTable::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	LocalSeat = SeatOf(Prisoner); // the seat may arrive after the session
	Pointed = INDEX_NONE;
	if (LocalSeat == INDEX_NONE || Prisoner->IsThirdPerson() || HandZone[LocalSeat].Num() == 0)
	{
		return;
	}
	const FTransform Fan = FanOf(LocalSeat) * GetActorTransform();
	if (URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands())
	{
		// The shoulder stays with the body while the head turns
		const FTransform Eye(Aim.ViewRot, Aim.ViewLoc);
		const FVector Shoulder = SeatPoints[LocalSeat]->GetComponentTransform().TransformPosition(SeatEye + FVector(-8.f, -20.f, -34.f));
		Hands->HoldCards(Fan.GetRelativeTransform(Eye), OwnFanRadius - 5.35f + 2.f, Eye.InverseTransformPosition(Shoulder));
	}
	// The card he looks at, by the way he turns alone: he may keep his eyes on the pile. Looking up at the others he chooses nothing.
	const float Down = FRotator::NormalizeAxis(Aim.ViewRot.Pitch);
	if (Down > -18.f)
	{
		return;
	}
	const TArray<int32>& Hand = HandZone[LocalSeat];
	float Best = 17.f;
	for (int32 i = 0; i < Hand.Num(); ++i)
	{
		if (Cards[Hand[i]].Id == RYPisti::Closed || Cards[Hand[i]].Seconds > 0.f)
		{
			continue;
		}
		const FRotator To = (FanCard(Fan, i, Hand.Num(), true, 0.f).GetLocation() - Aim.ViewLoc).Rotation();
		const float Away = FMath::Abs(FRotator::NormalizeAxis(Aim.ViewRot.Yaw - To.Yaw));
		if (Away < Best)
		{
			Best = Away;
			Pointed = Hand[i];
		}
	}
}

void APistiTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (Action != ERYTactileAction::Press || !Tactile)
	{
		return;
	}
	if (Shown.Phase != EPistiPhase::Play)
	{
		Tactile->LocalSendChoice(this, DealChoice);
	}
	else if (IsMyTurn() && Cards.IsValidIndex(Pointed) && Cards[Pointed].Id < RYPisti::NumCards)
	{
		SentCard = Cards[Pointed].Id;
		SentTime = GetWorld()->GetTimeSeconds();
		Tactile->LocalSendChoice(this, SentCard);
	}
}

FString APistiTable::GetTestState() const
{
	int32 Own = 0, Strange = 0;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		for (const int32 Index : HandZone[i])
		{
			(i == LocalSeat ? Own : Strange) += Cards[Index].Id != RYPisti::Closed;
		}
		if (i != LocalSeat && IsValid(Sitters[i]) && Sitters[i]->GetTactileComponent())
		{
			Strange += Sitters[i]->GetTactileComponent()->GetStationPrivate().Num();
		}
	}
	return FString::Printf(TEXT("%d %d %d %d %d %d %d"), static_cast<int32>(Shown.Phase), LocalSeat, Shown.Turn, Shown.Move, IsMyTurn() ? 1 : 0, Own, Strange);
}

bool APistiTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const int32 Me = SeatOf(Local);
	if (Me == INDEX_NONE)
	{
		return false;
	}
	Out.Title = INVTEXT("PİŞTİ");
	Out.bPanelAside = true;
	const int32 Seated = NumSeated();
	const bool bPair = Shown.Phase == EPistiPhase::Open ? Seated == 4 : Shown.Seats == 15;
	const TCHAR* Us = bPair ? TEXT("Siz") : TEXT("Sen");
	const int32 Mine = SideOf(Me);
	const float Now = ServerNow();
	const bool bCanDeal = Seated == 2 || Seated == 4;

	if (Shown.Phase == EPistiPhase::Open)
	{
		Out.Subtitle = INVTEXT("2 ya da 4 kişi oynanır");
		Out.Status = Seated == 4 ? INVTEXT("4 kişi hazır, karşındaki eşin") : Seated == 3 ? INVTEXT("4. oyuncu bekleniyor")
			: Seated == 2 ? INVTEXT("2 kişi hazır") : INVTEXT("Rakip bekleniyor");
		Out.StatusTone = bCanDeal ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
	}
	else
	{
		const bool bResult = Shown.Phase == EPistiPhase::Result && Now >= Shown.ReadyAt;
		Out.Subtitle = FText::FromString(bResult
			? FString::Printf(TEXT("Toplam: %s %d, Rakip %d"), Us, Shown.Total[Mine], Shown.Total[1 - Mine])
			: FString::Printf(TEXT("%s: %d kart, %d pişti\nRakip: %d kart, %d pişti"), Us, Shown.Taken[Mine], Shown.Pistis[Mine], Shown.Taken[1 - Mine], Shown.Pistis[1 - Mine]));
		if (bResult)
		{
			const int32 A = Shown.Points[Mine], B = Shown.Points[1 - Mine];
			Out.Status = FText::FromString(FString::Printf(TEXT("%s  %d - %d"), A == B ? TEXT("Berabere") : A > B ? (bPair ? TEXT("Kazandınız!") : TEXT("Kazandın!"))
				: (bPair ? TEXT("Kaybettiniz") : TEXT("Kaybettin")), A, B));
			Out.StatusTone = A == B ? ERYTactileHudTone::Neutral : A > B ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		}
		else if (GetWorld()->GetTimeSeconds() - PistiTime < 2.2)
		{
			Out.Status = INVTEXT("PİŞTİ!");
			Out.StatusTone = PistiSide == Mine ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		}
		else if (Shown.Phase == EPistiPhase::Play && Now >= Shown.ReadyAt)
		{
			const bool bMine = Shown.Turn == Me;
			Out.Status = bMine ? INVTEXT("Sıra sende") : FText::FromString(FString::Printf(TEXT("Sıra: %s"), *SitterName(Sitters[Shown.Turn & 3])));
			Out.StatusTone = bMine ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
			const float Left = FMath::Max(0.f, Shown.TurnEnd - Now);
			if (Left < 10.f || bMine)
			{
				FRYTactileHudMeter Clock;
				Clock.Label = INVTEXT("Süre");
				Clock.Value = FMath::Clamp(Left / FMath::Max(1.f, Shown.TurnEnd - Shown.ReadyAt), 0.f, 1.f);
				Clock.ValueText = FText::FromString(FString::Printf(TEXT("%d sn"), FMath::CeilToInt(Left)));
				Clock.Tone = Left < 6.f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Neutral;
				Out.Meters.Add(Clock);
			}
		}
	}
	const bool bDeal = Shown.Phase != EPistiPhase::Play;
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("LMB"), bDeal ? INVTEXT("Kartları Dağıt") : INVTEXT("Baktığın Kartı Oyna"), bDeal ? bCanDeal && Now >= Shown.ReadyAt : IsMyTurn()));
	Out.Controls.Add(FRYTactileHudControl(FText::FromString(RYUseKeys::KeyOf(ERYUse::Ride).GetFName().ToString()), INVTEXT("Kalk")));
	return true;
}
