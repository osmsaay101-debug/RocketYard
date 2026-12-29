#include "Activities/SeatedGameTable.h"
#include "Core/RYKeys.h"

#include "Activities/TableTea.h"
#include "Animation/RYRagdoll.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYUseKeys.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInterface.h"
#include "Misc/Guid.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

namespace RYSeatedTable
{
	// G-178, the right button: less than this is a click; how far he can look round and up and down (degrees)
	constexpr double ClickDegrees = 1.5;
	constexpr double MostYaw = 70.0;
	constexpr double LowestPitch = -70.0;
	constexpr double HighestPitch = 10.0;
	// ARYCameraManager::UpdateViewTargetInternal follows a held view this quickly (FollowSpeed)
	constexpr double CameraFollows = 6.0;
}

ASeatedGameTable::ASeatedGameTable()
	: SeatPose(ERYSeatPose::Cards)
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
}

void ASeatedGameTable::CreateTable(const TCHAR* Cloth)
{
	TableMesh->SetStaticMesh(LoadQuiet<UStaticMesh>(TEXT("/Game/Art/Props/YardTables/SM_Yard_Table.SM_Yard_Table")));
	TableMesh->SetRelativeScale3D(FVector(TableWide, TableWide, 1.f));
	if (UMaterialInterface* Worn = Cloth ? LoadQuiet<UMaterialInterface>(Cloth) : nullptr)
	{
		TableMesh->SetMaterialByName(TEXT("M_Yard_Cloth"), Worn);
	}
	const auto Small = [this](const TCHAR* Name, const TCHAR* Path, int32 Fades, int32 Gone)
	{
		UInstancedStaticMeshComponent* Mesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		Mesh->SetupAttachment(RootComponent);
		Mesh->SetStaticMesh(LoadQuiet<UStaticMesh>(Path));
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->SetCullDistances(Fades, Gone);
		Mesh->bDisableCollision = true;
		return Mesh;
	};
	Teas = Small(TEXT("Teas"), TEXT("/Game/Art/Props/YardTables/SM_Yard_Tea.SM_Yard_Tea"), 1800, 2200);
	Ashtrays = Small(TEXT("Ashtrays"), TEXT("/Game/Art/Props/YardTables/SM_Yard_Ashtray.SM_Yard_Ashtray"), 1800, 2200);
	Wisps = Small(TEXT("Wisps"), TEXT("/Game/Art/Props/YardTables/SM_Yard_Wisp.SM_Yard_Wisp"), 700, 700); // M_Yard_Wisp fades out before that
	Wisps->SetCastShadow(false);
	Wisps->SetNumCustomDataFloats(3); // where in its dance it is, how grey, how thick

	UStaticMesh* Stool = LoadQuiet<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_CardStool.SM_Dorm_CardStool"));
	const FVector BoxHalf(18.f, 18.f, 16.f);
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const FTransform Frame = SeatFrame(i);
		USceneComponent* Seat = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("Seat%d"), i));
		Seat->SetupAttachment(RootComponent);
		Seat->SetRelativeLocationAndRotation(Frame.TransformPosition(FVector(-StoolOut, 0.f, 0.f)), Frame.GetRotation());
		SeatPoints.Add(Seat);

		UStaticMeshComponent* Mesh = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Stool%d"), i));
		Mesh->SetupAttachment(RootComponent);
		Mesh->SetStaticMesh(Stool);
		Mesh->SetRelativeLocationAndRotation(Frame.TransformPosition(FVector(-StoolIn, 0.f, 0.f)), Frame.GetRotation());
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->SetCullDistance(4000.f);
		Stools.Add(Mesh);

		UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(*FString::Printf(TEXT("StoolBox%d"), i));
		Box->SetupAttachment(Mesh);
		Box->SetRelativeLocation(FVector(0.f, 0.f, BoxHalf.Z));
		Box->SetBoxExtent(BoxHalf);
		Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Box->SetCollisionResponseToAllChannels(ECR_Ignore);
		Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block); // G-276: an empty stool is walked around; OnRep_Sitters opens a taken one
		Box->CanCharacterStepUpOn = ECB_No;
		Box->SetCanEverAffectNavigation(false);
		StoolBoxes.Add(Box);
	}
}

void ASeatedGameTable::LayTheTable()
{
	if (GetNetMode() == NM_DedicatedServer || Teas->GetInstanceCount() > 0)
	{
		return;
	}
	const auto Rise = [this](const FVector& From, float Grey, float Thick, const FVector& Size)
	{
		const int32 Index = Wisps->AddInstance(FTransform(FRotator(0.f, Messy(Wisps->GetInstanceCount(), 21) * 180.f, 0.f), From, Size));
		Wisps->SetCustomData(Index, { 0.5f + 0.5f * Messy(Index + (GetUniqueID() & 63), 22), Grey, Thick });
	};
	for (int32 i = 0; i < NumSeats; ++i)
	{
		// Nobody puts his glass down as the others do
		const FTransform Frame = SeatFrame(i);
		const FTransform Tea = FTransform(FRotator(0.f, 35.f + Messy(i, 23) * 55.f, 0.f), FVector(TeaSpot, ClothHeight)) * Frame;
		Teas->AddInstance(Tea);
		Rise(Tea.TransformPosition(FVector(0.f, 0.f, 8.2f)), 0.f, 0.8f, FVector(0.9f, 0.9f, 0.85f));
		if (i % 2 == 0)
		{
			const FTransform Tray = FTransform(FRotator(0.f, 150.f + Messy(i, 24) * 40.f, 0.f), FVector(AshtraySpot, ClothHeight)) * Frame;
			Ashtrays->AddInstance(Tray);
			Rise(Tray.TransformPosition(FVector(5.f, 0.f, 2.7f)), 1.f, 1.f, FVector(0.6f, 0.6f, 1.6f)); // from the tip of the lit cigarette
		}
	}
}

void ASeatedGameTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASeatedGameTable, Sitters);
	DOREPLIFETIME(ASeatedGameTable, Ask);
}

void ASeatedGameTable::BeginPlay()
{
	Super::BeginPlay();
	LayTheTable();
	ATableTea::LayOn(this); // G-174: the tea can be drunk
	UpdateStools(0.f, true);
}

void ASeatedGameTable::EndPlay(const EEndPlayReason::Type EndPlayReason)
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

FTransform ASeatedGameTable::SeatFrame(int32 Seat)
{
	// Stool 1 stands to the right of stool 0: the turn goes round to the right, as it is played
	return FTransform(FRotator(0.f, -90.f * Seat, 0.f));
}

ASeatedGameTable* ASeatedGameTable::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<ASeatedGameTable>(Seat->GetOwner()) : nullptr;
}

int32 ASeatedGameTable::SeatOf(const ACH_Prisoner* Prisoner) const
{
	USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? SeatPoints.IndexOfByKey(Seat) : INDEX_NONE;
}

float ASeatedGameTable::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
}

uint32 ASeatedGameTable::RandomBits()
{
	const FGuid Bits = FGuid::NewGuid();
	return Bits.A ^ Bits.D; // the parts of a GUID without fixed bits
}

float ASeatedGameTable::Messy(int32 Seed, int32 Salt)
{
	return FRandomStream(Seed * 7919 + Salt * 104729 + 17).FRandRange(-1.f, 1.f);
}

// ---------------------------------------------------------------------------------------------------------------------
// Server: sitting down and getting up

FText ASeatedGameTable::GetInteractPrompt_Implementation() const
{
	// Whoever only watches reads here how it stands
	const FString Score = ScoreLine();
	if (IsGameOn() || NumSeated() >= NumSeats)
	{
		const TCHAR* Words = IsGameOn() ? TEXT("Oyun Sürüyor") : TEXT("Masa Dolu");
		return FText::FromString(Score.IsEmpty() ? FString(Words) : FString::Printf(TEXT("%s: %s"), Words, *Score));
	}
	return RYUseKeys::Line(ERYUse::Ride, Score.IsEmpty() ? FString(SitWords) : FString::Printf(TEXT("%s (%s)"), SitWords, *Score));
}

int32 ASeatedGameTable::NumSeated() const
{
	int32 Num = 0;
	for (const TObjectPtr<ACH_Prisoner>& Sitter : Sitters)
	{
		Num += Sitter != nullptr;
	}
	return Num;
}

void ASeatedGameTable::Tell(int32 Seat, const FString& Message) const
{
	if (APC_PrisonerController* Player = SeatPlayer[Seat].Get())
	{
		Player->Client_ShowStatusMessage(FText::FromString(Message), ENotifySeverity::Info);
	}
}

void ASeatedGameTable::TellAll(const FString& Message) const
{
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Tell(i, Message);
	}
}

int32 ASeatedGameTable::SeatOfPlayer(const APC_PrisonerController* PC) const
{
	const int32 Seat = SeatOf(PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr);
	return Seat != INDEX_NONE && SeatPlayer[Seat].Get() == PC ? Seat : INDEX_NONE;
}

void ASeatedGameTable::SendPrivate(int32 Seat, const TArray<uint8>& Private) const
{
	URYTactileComponent* Tactile = IsValid(Sitters[Seat]) ? Sitters[Seat]->GetTactileComponent() : nullptr;
	if (Tactile && Tactile->GetActiveStation() == this)
	{
		Tactile->ServerSetPrivate(Private);
	}
}

void ASeatedGameTable::Interact_Implementation(AController* Interactor)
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
	int32 Kept = INDEX_NONE;
	if (IsGameOn())
	{
		// Only whoever got up in this hand may come back to his place in it; anybody else joins with the next one
		for (int32 i = 0; i < NumSeats; ++i)
		{
			Kept = !Sitters[i] && IsInHand(i) && !KeptFor[i].IsEmpty() && KeptFor[i] == SeatKeyOf(Player) ? i : Kept;
		}
		if (Kept == INDEX_NONE)
		{
			Say(TEXT("Oyun sürüyor. El bitince oturabilirsin."));
			return;
		}
	}
	if (!SitDown(Prisoner, Player, Kept))
	{
		Say(NumSeated() >= NumSeats ? TEXT("Masa dolu.") : TEXT("Taburenin yerinde biri duruyor."));
	}
}

bool ASeatedGameTable::SitDown(ACH_Prisoner* Prisoner, APC_PrisonerController* Player, int32 Only)
{
	// The free stool nearest to him, unless another body stands there
	const FVector At = Prisoner->GetActorLocation();
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const float Radius = Prisoner->GetCapsuleComponent() ? Prisoner->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GameTableSeat), false, Prisoner);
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
		if (!Sitters[i] && (Only == INDEX_NONE || Only == i) && Away < Nearest && !IsTaken(Place))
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
	Prisoner->SitInSeat(SeatPoints[Seat], SeatPose);
	if (SeatOf(Prisoner) != Seat)
	{
		return false;
	}
	Sitters[Seat] = Prisoner;
	SeatPlayer[Seat] = Player;
	KeptFor[Seat] = SeatKeyOf(Player); // should his connection break, there is nobody left to ask
	bAway[Seat] = false;
	AutoMoves[Seat] = 0;
	SatAs[Seat] = ++SatLast;
	if (!Prisoner->GetTactileComponent()->ServerBeginSession(this))
	{
		Leave(Seat);
		return false;
	}
	SeatTaken(Seat); // after the session has begun: his hand goes to him through it
	if (!GetWorldTimerManager().IsTimerActive(WatchTimer))
	{
		GetWorldTimerManager().SetTimer(WatchTimer, this, &ASeatedGameTable::VacateLost, 0.5f, true);
	}
	OnRep_Sitters();
	ForceNetUpdate();
	return true;
}

void ASeatedGameTable::Leave(int32 Seat)
{
	if (!HasAuthority() || Seat < 0 || Seat >= NumSeats || (!Sitters[Seat] && SeatPlayer[Seat].IsExplicitlyNull()))
	{
		return;
	}
	ACH_Prisoner* Prisoner = Sitters[Seat];
	APC_PrisonerController* Player = SeatPlayer[Seat].Get();
	const FString Name = SitterName(Prisoner);
	if (Player || !IsInHand(Seat))
	{
		KeptFor[Seat] = IsInHand(Seat) ? SeatKeyOf(Player) : FString(); // without a player it stays whose it was when he sat down
	}
	// Out of the books first: ending the session below comes back here
	Sitters[Seat] = nullptr;
	SeatPlayer[Seat].Reset();
	bAway[Seat] = false;
	AutoMoves[Seat] = 0;
	SeatLeft(Seat, Name);
	if (Player && IsInHand(Seat))
	{
		Player->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("El bitene kadar yerin duruyor: masaya bakıp %s ile geri oturabilirsin."), *RYUseKeys::Tag(ERYUse::Ride))), ENotifySeverity::Info);
	}
	if (Ask.IsOpen())
	{
		if (Ask.Seat == Seat)
		{
			CloseAsk();
		}
		else
		{
			Ask.Yes &= ~(1 << Seat);
			CheckAsk(); // perhaps he was the only one who had not said yes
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

void ASeatedGameTable::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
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

void ASeatedGameTable::VacateLost()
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

void ASeatedGameTable::StandUp(ACH_Prisoner* Prisoner, int32 Seat) const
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
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GameTableStandUp), false, Prisoner);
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
// Server: who is away, another game, what everybody has collected (G-153)

void ASeatedGameTable::MarkMove(int32 Seat, bool bByServer)
{
	bAway[Seat] = bByServer;
	AutoMoves[Seat] = bByServer ? AutoMoves[Seat] : 0;
}

void ASeatedGameTable::CountAutoMove(int32 Seat)
{
	if (IsValid(Sitters[Seat]) && ++AutoMoves[Seat] >= MaxAutoMoves)
	{
		Tell(Seat, TEXT("Bir süredir oynamıyorsun, yerini boşalttık. İstediğinde yine otur."));
		Leave(Seat);
	}
}

float ASeatedGameTable::TurnTimeOf(int32 Seat, float Whole) const
{
	return !Sitters[Seat] ? GoneTurnSeconds : bAway[Seat] ? AwayTurnSeconds : Whole;
}

bool ASeatedGameTable::HandleAsk(int32 Seat, int32 Choice)
{
	if (Choice == NoChoice)
	{
		if (Ask.IsOpen())
		{
			const int32 Asked = Ask.Seat;
			CloseAsk();
			if (Seat != Asked)
			{
				AskAgainAt[Asked] = ServerNow() + AskPause;
				TellAll(FString::Printf(TEXT("%s istemedi, oyun aynı kalıyor."), *SitterName(Sitters[Seat])));
			}
		}
		return true;
	}
	const int32 Kind = Choice - KindChoice;
	if (Kind < 0 || Kind >= NumGameKinds())
	{
		return false;
	}
	if (Ask.IsOpen() && Ask.Seat != Seat)
	{
		if (Kind == Ask.Kind) // otherwise he answers a question that has changed in the meantime
		{
			Ask.Yes |= 1 << Seat;
			CheckAsk();
			ForceNetUpdate();
		}
		return true;
	}
	if (Kind == GetGameKind() || Kind == Ask.Kind || (!Ask.IsOpen() && ServerNow() < AskAgainAt[Seat]))
	{
		return true;
	}
	Ask.Kind = static_cast<uint8>(Kind);
	Ask.Seat = static_cast<uint8>(Seat);
	Ask.Yes = static_cast<uint8>(1 << Seat);
	Ask.bFirst = true;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Ask.bFirst &= !Sitters[i] || SatAs[i] >= SatAs[Seat];
	}
	Ask.Until = ServerNow() + AskSeconds;
	GetWorldTimerManager().SetTimer(AskTimer, this, &ASeatedGameTable::AskRanOut, AskSeconds, false);
	CheckAsk();
	ForceNetUpdate();
	return true;
}

void ASeatedGameTable::CloseAsk()
{
	Ask = FRYTableAsk();
	GetWorldTimerManager().ClearTimer(AskTimer);
	ForceNetUpdate();
}

void ASeatedGameTable::CheckAsk()
{
	bool bAll = Ask.IsOpen() && !IsGameOn() && NumSeated() > 0;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		bAll &= !Sitters[i] || (Ask.Yes & (1 << i));
	}
	if (bAll)
	{
		const int32 Kind = Ask.Kind;
		CloseAsk();
		ChangeGameKind(Kind);
	}
}

void ASeatedGameTable::AskRanOut()
{
	const FRYTableAsk Asked = Ask;
	CloseAsk();
	if (!Asked.IsOpen() || IsGameOn())
	{
		return;
	}
	if (Asked.bFirst)
	{
		ChangeGameKind(Asked.Kind);
		return;
	}
	AskAgainAt[Asked.Seat & 3] = ServerNow() + AskPause;
	TellAll(TEXT("Herkes onaylamadı, oyun aynı kalıyor."));
}

void ASeatedGameTable::Announce(const FString& Message, float In)
{
	GetWorldTimerManager().SetTimer(AnnounceTimer, FTimerDelegate::CreateWeakLambda(this, [this, Message]()
	{
		constexpr double Near = 700.0;
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			APC_PrisonerController* Player = Cast<APC_PrisonerController>(It->GetController());
			if (Player && FVector::DistSquared(It->GetActorLocation(), GetActorLocation()) < FMath::Square(Near))
			{
				Player->Client_ShowStatusMessage(FText::FromString(Message), ENotifySeverity::Success);
			}
		}
	}), FMath::Max(0.05f, In), false);
}

FString ASeatedGameTable::SeatKeyOf(const APC_PrisonerController* PC)
{
	const APS_Prisoner* PS = PC ? PC->GetPlayerState<APS_Prisoner>() : nullptr;
	return PS ? PS->GetPlayerKey() : PC ? PC->GetPathName() : FString();
}

const UObject* ASeatedGameTable::KeyOf(const APC_PrisonerController* PC)
{
	const UObject* State = PC ? PC->GetPlayerState<APlayerState>() : nullptr;
	return State ? State : PC;
}

int32 ASeatedGameTable::JoinCount(int32 Seat, int32 Start, int32 Worse)
{
	for (auto It = Counts.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent(); // left the server
		}
	}
	const UObject* Key = KeyOf(SeatPlayer[Seat].Get());
	if (!Key)
	{
		return Start;
	}
	const FCount* Own = Counts.Find(Key);
	if (Own && (Worse == 0 || Own->Hands == HandsPlayed))
	{
		return Own->Points;
	}
	FCount New;
	New.Points = Own ? Own->Points : Start;
	bool bAny = false;
	for (const TPair<TWeakObjectPtr<const UObject>, FCount>& Other : Counts)
	{
		if (Worse != 0 && Other.Value.Hands == HandsPlayed)
		{
			New.Points = Worse < 0 ? FMath::Min(New.Points, Other.Value.Points) : FMath::Max(New.Points, Other.Value.Points);
			bAny = true;
		}
	}
	if (Worse != 0 && !bAny)
	{
		// Nobody is left who played this match from the start: it begins again
		Counts.Reset();
		HandsPlayed = 0;
		New.Points = Start;
	}
	New.Hands = HandsPlayed;
	Counts.Add(Key, New);
	return New.Points;
}

int32 ASeatedGameTable::AddToCount(int32 Seat, int32 Points)
{
	const UObject* Key = Sitters[Seat] ? KeyOf(SeatPlayer[Seat].Get()) : nullptr;
	if (!Key)
	{
		return 0; // the server played for an empty stool
	}
	FCount& Count = Counts.FindOrAdd(Key);
	Count.Points += Points;
	++Count.Hands;
	return Count.Points;
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine

void ASeatedGameTable::OnRep_Sitters()
{
	WakeUp(); // the stools move
	for (int32 i = 0; i < StoolBoxes.Num(); ++i)
	{
		StoolBoxes[i]->SetCollisionResponseToChannel(ECC_Pawn, i < NumSeats && Sitters[i] ? ECR_Ignore : ECR_Block);
	}
}

void ASeatedGameTable::WakeUp()
{
	if (HasActorBegunPlay() || IsActorBeginningPlay())
	{
		SetActorTickEnabled(true);
	}
}

void ASeatedGameTable::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	LocalSitter = Prisoner;
	LocalSeat = SeatOf(Prisoner);
	bInfoOpen = false;
	bFromAbove = bTabHeld = false;
	TopShare = 0.f;
	Pointer = FVector2D(0.0, -0.12);
	ViewTurn = FRotator::ZeroRotator;
	bTurning = false;
	bWasThirdPerson = Prisoner && Prisoner->IsThirdPerson();
	if (bWasThirdPerson)
	{
		Prisoner->ToggleCameraPerspective(); // his own head would be in the way
	}
	WakeUp();
}

void ASeatedGameTable::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	LocalSeat = SeatOf(Prisoner); // the seat may arrive after the session
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (Tactile && LocalSeat != INDEX_NONE)
	{
		const APlayerController* PC = Cast<APlayerController>(Prisoner->GetController());
		if (PC && PC->WasInputKeyJustPressed(EKeys::H))
		{
			LocalToggleRules();
		}
		if (bTabHeld && !(PC && PC->IsInputKeyDown(EKeys::Tab)))
		{
			bFromAbove = bTabHeld = false;
		}
		const FVector OldEye = EyeNow();
		const FRotator OldView = ViewNow();
		const float OldFov = FovNow();
		const float OldShare = TopShare;
		TopShare = FMath::Clamp(TopShare + (bFromAbove ? DeltaSeconds : -DeltaSeconds) / TopSeconds, 0.f, 1.f);
		FVector Eye = EyeNow();
		FRotator View = ViewNow();
		float Fov = FovNow();
		if (TopShare != OldShare)
		{
			// The camera only follows softly, half a second behind: it is sent so far ahead that it is where it should be now
			const double Ahead = 1.0 / FMath::Clamp(RYSeatedTable::CameraFollows * DeltaSeconds, 0.02, 1.0) - 1.0;
			Eye += (Eye - OldEye) * Ahead;
			View.Pitch += (View.Pitch - OldView.Pitch) * Ahead;
			View.Yaw += (View.Yaw - OldView.Yaw) * Ahead;
			Fov += (Fov - OldFov) * static_cast<float>(Ahead);
			TactileLocalLook(Prisoner, FVector2D::ZeroVector); // the pointer stays on the screen
		}
		Tactile->LocalHoldCloseUp(SeatPoints[LocalSeat]->GetComponentTransform().TransformPosition(Eye), View, FMath::Clamp(Fov, 40.f, 120.f));
		KeepViewFree(true);
	}
}

void ASeatedGameTable::KeepViewFree(bool bSits)
{
	const UWorld* World = GetWorld();
	if (!World || (bSits && World->GetTimeSeconds() < NextLook))
	{
		return;
	}
	NextLook = bSits ? World->GetTimeSeconds() + 0.25 : 0.0; // four times a second is soon enough
	if (APlayerController* Before = LeftOutFor.Get())
	{
		for (const TWeakObjectPtr<AActor>& One : LeftOut)
		{
			Before->HiddenActors.Remove(One.Get());
		}
	}
	LeftOut.Reset();
	APlayerController* PC = LocalSitter.IsValid() ? Cast<APlayerController>(LocalSitter->GetController()) : nullptr;
	LeftOutFor = PC;
	if (!bSits || !PC || LocalSeat == INDEX_NONE)
	{
		return;
	}
	// From a step behind the eye to the own back, a stool wide
	const FTransform Seat = SeatFrame(LocalSeat) * GetActorTransform();
	TArray<FOverlapResult> Near;
	World->OverlapMultiByObjectType(Near, Seat.TransformPosition(FVector(-112.f, 0.f, 100.f)), Seat.GetRotation(), FCollisionObjectQueryParams(ECC_Pawn),
		FCollisionShape::MakeBox(FVector(36.f, 34.f, 80.f)));
	for (const FOverlapResult& Hit : Near)
	{
		AActor* Who = Hit.GetActor();
		const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Who);
		if (Who && Who != LocalSitter.Get() && !(Prisoner && SeatOf(Prisoner) != INDEX_NONE) && !PC->HiddenActors.Contains(Who))
		{
			LeftOut.Add(Who);
			PC->HiddenActors.Add(Who);
		}
	}
}

FRotator ASeatedGameTable::GetSeatLook(const ACH_Prisoner* Prisoner) const
{
	const bool bOwn = Prisoner && Prisoner == LocalSitter.Get();
	return FRotator(SeatViewPitch, 0.f, 0.f) + (bOwn ? ViewTurn : FRotator::ZeroRotator);
}

FRotator ASeatedGameTable::ViewNow() const
{
	// From above he sees the table as it is, however he had turned his head
	const double Yaw = LocalSeat != INDEX_NONE ? SeatPoints[LocalSeat]->GetComponentRotation().Yaw : 0.0;
	const double Share = FMath::SmoothStep(0.0, 1.0, static_cast<double>(TopShare));
	return FRotator(FMath::Lerp(SeatViewPitch + ViewTurn.Pitch, static_cast<double>(TopPitch), Share), Yaw + ViewTurn.Yaw * (1.0 - Share), 0.0);
}

FVector ASeatedGameTable::EyeNow() const
{
	return FMath::Lerp(SeatEye, TopEye, FMath::SmoothStep(0.0, 1.0, static_cast<double>(TopShare)));
}

float ASeatedGameTable::FovNow() const
{
	return FMath::Lerp(SeatFov, TopFov, FMath::SmoothStep(0.f, 1.f, TopShare));
}

bool ASeatedGameTable::TakeTurnButton(ERYTactileAction& Action)
{
	if (Action == ERYTactileAction::AltPress)
	{
		bTurning = LocalSeat != INDEX_NONE;
		TurnMoved = 0.0;
		return !bTurning;
	}
	if (Action == ERYTactileAction::AltRelease)
	{
		const bool bClick = bTurning && TurnMoved < RYSeatedTable::ClickDegrees;
		bTurning = false;
		Action = ERYTactileAction::AltPress;
		return bClick;
	}
	return true;
}

bool ASeatedGameTable::TactileLocalKey(ACH_Prisoner* Prisoner, const FKey& Key)
{
	if (Key != EKeys::T || LocalSeat == INDEX_NONE)
	{
		return false;
	}
	ViewTurn = FRotator::ZeroRotator; // the camera glides back by itself
	return true;
}

bool ASeatedGameTable::TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move)
{
	if (bTurning)
	{
		TurnMoved += Move.Size() * TurnSpeed;
		if (TurnMoved >= RYSeatedTable::ClickDegrees)
		{
			// The pointer stays where it is on the screen
			ViewTurn.Yaw = FMath::Clamp(ViewTurn.Yaw + Move.X * TurnSpeed, -RYSeatedTable::MostYaw, RYSeatedTable::MostYaw);
			ViewTurn.Pitch = FMath::Clamp(ViewTurn.Pitch + Move.Y * TurnSpeed, RYSeatedTable::LowestPitch - SeatViewPitch, RYSeatedTable::HighestPitch - SeatViewPitch);
		}
		return true;
	}
	// Never off the screen: a narrow window shows less of the sides, a wide one more (G-174)
	const double High = FMath::Tan(FMath::DegreesToRadians(FovNow() * 0.5)) * 9.0 / 16.0;
	double Wide = High * 16.0 / 9.0;
	const APlayerController* PC = Prisoner ? Cast<APlayerController>(Prisoner->GetController()) : nullptr;
	int32 X = 0, Y = 0;
	if (PC)
	{
		PC->GetViewportSize(X, Y);
	}
	if (X > 0 && Y > 0)
	{
		Wide = High * X / Y;
	}
	Pointer += Move * (FMath::DegreesToRadians(static_cast<double>(PointerSpeed)) * High * 16.0 / 9.0);
	Pointer.X = FMath::Clamp(Pointer.X, -Wide * 0.97, Wide * 0.97);
	Pointer.Y = FMath::Clamp(Pointer.Y, -High * 0.96, High * 0.96);
	return true;
}

FRYTactileAim ASeatedGameTable::PointerAim() const
{
	FRYTactileAim Aim;
	if (LocalSeat != INDEX_NONE)
	{
		const FTransform Seat = SeatPoints[LocalSeat]->GetComponentTransform();
		Aim.ViewLoc = Seat.TransformPosition(EyeNow());
		Aim.ViewDir = ViewNow().RotateVector(FVector(1.0, Pointer.X, Pointer.Y)).GetSafeNormal();
		Aim.ViewRot = Aim.ViewDir.Rotation();
	}
	return Aim;
}

void ASeatedGameTable::PointAt(const FVector& World)
{
	if (LocalSeat == INDEX_NONE)
	{
		return;
	}
	const FTransform Seat = SeatPoints[LocalSeat]->GetComponentTransform();
	const FVector To = ViewNow().UnrotateVector(World - Seat.TransformPosition(EyeNow()));
	if (To.X > 1.0)
	{
		Pointer = FVector2D(To.Y / To.X, To.Z / To.X);
		TactileLocalLook(LocalPlayer(), FVector2D::ZeroVector); // keeps it on the screen
	}
}

bool ASeatedGameTable::TactilePointer(FVector& OutAt) const
{
	const FRYTactileAim Aim = PointerAim();
	OutAt = Aim.ViewLoc + Aim.ViewDir * 60.f;
	return LocalSeat != INDEX_NONE;
}

void ASeatedGameTable::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	if (bWasThirdPerson && Prisoner && !Prisoner->IsThirdPerson())
	{
		Prisoner->ToggleCameraPerspective();
	}
	bWasThirdPerson = false;
	bInfoOpen = bFromAbove = bTabHeld = false;
	TopShare = 0.f;
	bTurning = false;
	ViewTurn = FRotator::ZeroRotator;
	KeepViewFree(false);
	LocalSitter.Reset();
	LocalSeat = INDEX_NONE;
	WakeUp();
}

void ASeatedGameTable::LocalToggleInfo()
{
	const APlayerController* PC = LocalSitter.IsValid() ? Cast<APlayerController>(LocalSitter->GetController()) : nullptr;
	bTabHeld = LocalSeat != INDEX_NONE && PC && PC->IsInputKeyDown(EKeys::Tab);
	bFromAbove = LocalSeat != INDEX_NONE && (bTabHeld || !bFromAbove);
}

void ASeatedGameTable::LocalToggleRules()
{
	bInfoOpen = LocalSeat != INDEX_NONE && !bInfoOpen;
}

void ASeatedGameTable::TrimHud(FRYTactileHudState& Out) const
{
	if (bInfoOpen)
	{
		Out.StatusTail = FText::GetEmpty(); // the clock and the points stand on the card
		TArray<FString> Lines;
		for (const FString& Part : { Out.Subtitle.ToString(), RulesText(), RYKeys::InText(TEXT("[TAB] basılı: tepeden bak\n[SAĞ TIK] basılı + fare: etrafa bak\n[T] kamerayı sıfırla")) })
		{
			if (!Part.IsEmpty())
			{
				Lines.Add(Part);
			}
		}
		Out.Subtitle = FText::FromString(FString::Join(Lines, TEXT("\n")));
		Out.Info = FRYTactileHudControl(INVTEXT("H"), INVTEXT("Kapat"));
		return;
	}
	Out.bPanelAside = false;
	Out.bThin = true;
	Out.BottomOffset = LineOffset;
	Out.Subtitle = Out.ProgressText = FText::GetEmpty();
	Out.Progress = -1.f;
	Out.Meters.Reset();
	Out.TallyDone = Out.TallyOf = 0;
	Out.Info = ViewTurn.IsNearlyZero(0.5) ? FRYTactileHudControl(INVTEXT("TAB"), FText::FromString(TEXT("Tepeden bak   ") + RYKeys::InText(TEXT("[H] kurallar")))) : FRYTactileHudControl(INVTEXT("T"), INVTEXT("Kamerayı sıfırla"));
}

FString ASeatedGameTable::SitterName(const ACH_Prisoner* Prisoner)
{
	const APlayerState* PS = Prisoner ? Prisoner->GetPlayerState() : nullptr;
	const FString Name = PS ? PS->GetPlayerName() : FString();
	return Name.IsEmpty() ? FString(TEXT("Rakip")) : Name;
}

FString ASeatedGameTable::NameFor(int32 Seat, int32 Me) const
{
	if (Seat < 0 || Seat >= NumSeats)
	{
		return FString(TEXT("Rakip"));
	}
	return Seat == Me ? FString(TEXT("Sen")) : Sitters[Seat] ? SitterName(Sitters[Seat]) : FString(TEXT("Boş tabure"));
}

FString ASeatedGameTable::ScoresOf(const int16* Totals, int32 Start, int32 Me) const
{
	TArray<FString> Parts;
	bool bAny = false;
	for (int32 k = 0; k < NumSeats; ++k)
	{
		const int32 Seat = (FMath::Max(0, Me) + k) % NumSeats;
		if (Sitters[Seat])
		{
			Parts.Add(FString::Printf(TEXT("%s %d"), *NameFor(Seat, Me).Left(12), Totals[Seat]));
			bAny |= Totals[Seat] != Start;
		}
	}
	return bAny ? FString::Join(Parts, TEXT(", ")) : FString();
}

FRYTactileHudControl ASeatedGameTable::UpControl()
{
	return FRYTactileHudControl(FText::FromString(RYUseKeys::KeyOf(ERYUse::Ride).GetFName().ToString()), INVTEXT("Kalk"));
}

int32 ASeatedGameTable::AskChoice(int32 Me, bool bAlt) const
{
	if (Me == INDEX_NONE || IsGameOn())
	{
		return INDEX_NONE;
	}
	if (Ask.IsOpen())
	{
		if (!bAlt)
		{
			return NoChoice;
		}
		if (Ask.Seat != Me)
		{
			return KindChoice + Ask.Kind;
		}
	}
	else if (!bAlt)
	{
		return INDEX_NONE;
	}
	// The next game; whoever asks already goes on from the one he asked for
	int32 Kind = ((Ask.IsOpen() ? static_cast<int32>(Ask.Kind) : GetGameKind()) + 1) % NumGameKinds();
	Kind = Kind == GetGameKind() ? (Kind + 1) % NumGameKinds() : Kind;
	return KindChoice + Kind;
}

bool ASeatedGameTable::AskHud(int32 Me, FRYTactileHudState& Out) const
{
	if (!Ask.IsOpen() || IsGameOn())
	{
		return false;
	}
	const TCHAR* What = GameKindName(Ask.Kind);
	const int32 Left = FMath::Max(0, FMath::CeilToInt(Ask.Until - ServerNow()));
	const bool bMine = Ask.Seat == Me;
	const bool bYes = (Ask.Yes & (1 << Me)) != 0;
	FString Line;
	if (!bYes)
	{
		Line = Ask.bFirst ? FString::Printf(TEXT("%s %s istiyor, %d sn sonra değişir"), *NameFor(Ask.Seat, Me), What, Left)
			: FString::Printf(TEXT("%s %s istiyor, uyar mı? (%d)"), *NameFor(Ask.Seat, Me), What, Left);
	}
	else
	{
		Line = Ask.bFirst ? FString::Printf(TEXT("%s: itiraz yoksa %d sn sonra"), What, Left)
			: FString::Printf(TEXT("%s: onay %d/%d (%d)"), What, FMath::CountBits64(Ask.Yes), NumSeated(), Left);
	}
	Out.Status = FText::FromString(Line);
	Out.StatusTone = ERYTactileHudTone::Warn;
	Out.Controls.Reset();
	Out.Controls.Add(FRYTactileHudControl(KeyLeft(), bMine ? INVTEXT("Vazgeç") : INVTEXT("Olmaz"), !bYes));
	if (!bYes)
	{
		Out.Controls.Add(FRYTactileHudControl(KeyRight(), INVTEXT("Olur"), true));
	}
	else if (bMine && NumGameKinds() > 2)
	{
		Out.Controls.Add(FRYTactileHudControl(KeyRight(), INVTEXT("Başka oyun")));
	}
	Out.Controls.Add(UpControl());
	return true;
}

bool ASeatedGameTable::UpdateStools(float DeltaSeconds, bool bAtOnce)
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

void ASeatedGameTable::PlaySoundAt(USoundBase* Sound, const FVector& Local, float Volume) const
{
	if (Sound)
	{
		URYTactileFX::Sound(this, Sound, ERYProcSfx::None, GetActorTransform().TransformPosition(Local), Volume, FMath::FRandRange(0.95f, 1.05f));
	}
}

void ASeatedGameTable::PlayClip(ACH_Prisoner* Prisoner, UAnimSequence* Clip)
{
	if (Prisoner)
	{
		Prisoner->PlayOneShot(Clip);
	}
}

USoundBase* ASeatedGameTable::OneOf(const TArray<TObjectPtr<USoundBase>>& From)
{
	return From.Num() > 0 ? From[FMath::RandRange(0, From.Num() - 1)].Get() : nullptr;
}

void ASeatedGameTable::AddSound(TArray<TObjectPtr<USoundBase>>& To, const TCHAR* Path)
{
	if (USoundBase* Sound = LoadQuiet<USoundBase>(Path))
	{
		To.Add(Sound);
	}
}

FRYTactileHudMeter ASeatedGameTable::ClockMeter(float Left, float Whole)
{
	FRYTactileHudMeter Clock;
	Clock.Label = INVTEXT("Süre");
	Clock.Value = FMath::Clamp(Left / FMath::Max(1.f, Whole), 0.f, 1.f);
	Clock.ValueText = FText::FromString(FString::Printf(TEXT("%d sn"), FMath::CeilToInt(Left)));
	Clock.Tone = Left < 6.f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Neutral;
	return Clock;
}
