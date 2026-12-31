#include "Activities/Instrument.h"
#include "Misc/PackageName.h"
#include "Activities/DormFixture.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYKeys.h"
#include "Core/RYLookTypes.h"
#include "Core/RYUseKeys.h"
#include "Engine/DataTable.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Environment/SeaWaterVolume.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "Player/RYHandRig.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace InstrumentLocal
{
	/** Where the bağlama leans, in the space of the dorm's decoration (ADormFixture of the type Decor); from the cell model
	 *  (Tools/Blender/build_dorm_cell_decor_g47.py, cell 2) */
	const FTransform BaglamaHome(FRotator(10.6f, 0.f, 2.865f), FVector(-406.5, -358.0, 2.8));
	/** The box the look hits, in the bağlama's own space (its neck is +Z) */
	const FVector BaglamaBoxAt(0.0, 0.0, 52.0);
	const FVector BaglamaBox(14.0, 14.0, 56.0);

	/** G-358: its measures (cm along the neck from the bowl's end): the bowl touches the ground here and is so deep, the head there and so deep; its middle */
	constexpr double BowlAlong = 17.0, BowlDeep = 10.6, HeadAlong = 107.0, HeadDeep = 3.4, MiddleAlong = 60.0;

	const FVector PianoEye(6.0, 0.0, 128.0);

	/** G-353: the eight notes: the key, half tones over the lower Do. On the bağlama two strings a fifth apart: the same four frets, a finger each */
	struct FNote
	{
		FKey Key;
		int32 Step;
		const TCHAR* Name;
	};
	const TArray<FNote>& Notes()
	{
		static const TArray<FNote> All = { { EKeys::One, 0, TEXT("Do") }, { EKeys::Two, 2, TEXT("Re") }, { EKeys::Three, 4, TEXT("Mi") }, { EKeys::Four, 5, TEXT("Fa") },
			{ EKeys::Five, 7, TEXT("Sol") }, { EKeys::Six, 9, TEXT("La") }, { EKeys::Seven, 11, TEXT("Si") }, { EKeys::Eight, 12, TEXT("Do") } };
		return All;
	}

	/** The bağlama's neck in its own space (Tools/Blender/build_dorm_games_g323.py): the frets the four fingers press, the middle of the wood, the two strings (+Y is up) */
	constexpr int32 Frets[4] = { 5, 7, 9, 10 };
	constexpr double Nut = 100.0, Bridge = 10.0, NeckMiddle = -0.1, StringY = 0.7;
	double FretAt(int32 Fret)
	{
		return Nut - (Nut - Bridge) * (1.0 - FMath::Pow(2.0, -Fret / 12.0)) + 1.2; // the finger lies just behind the fret, on the side of the pegs
	}

	template <typename T>
	T* Load(const FString& Path)
	{
		return Cast<T>(StaticLoadObject(T::StaticClass(), nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
	}

	ACH_Prisoner* LocalPrisoner(const UWorld* World)
	{
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		return PC && PC->IsLocalController() ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	}

	/** The camera of his own view: a prisoner has a second one behind him */
	UCameraComponent* EyesOf(const ACH_Prisoner* Prisoner)
	{
		TInlineComponentArray<UCameraComponent*> Cameras(Prisoner);
		UCameraComponent* const* Found = Cameras.FindByPredicate([](const UCameraComponent* C) { return C->GetFName() == TEXT("FirstPersonCamera"); });
		return Found ? *Found : nullptr;
	}

	void Tell(const APawn* Who, const TCHAR* Text)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Info);
		}
	}
}

ARYInstrument::ARYInstrument()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(10.f);
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Root);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCanEverAffectNavigation(false);
	Body->SetCullDistance(4000.f);

	InView = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("InView"));
	InView->SetupAttachment(Root);
	InView->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	InView->SetCanEverAffectNavigation(false);
	InView->SetCastShadow(false);
	InView->SetVisibility(false);
	InView->SetHiddenInSceneCapture(true);

	UseBox = CreateDefaultSubobject<UBoxComponent>(TEXT("UseBox"));
	UseBox->SetupAttachment(Root);
	UseBox->SetCollisionEnabled(ECollisionEnabled::NoCollision); // until it knows what it is
	UseBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	UseBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	UseBox->SetGenerateOverlapEvents(false);
	UseBox->SetCanEverAffectNavigation(false);

	SeatPoint = CreateDefaultSubobject<USceneComponent>(TEXT("SeatPoint"));
	SeatPoint->SetupAttachment(Root);

	auto MakeKeys = [this](const FName Name, const TCHAR* Path)
	{
		UInstancedStaticMeshComponent* Keys = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		Keys->SetupAttachment(Root);
		Keys->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Keys->SetCanEverAffectNavigation(false);
		Keys->SetCullDistance(3500.f);
		ConstructorHelpers::FObjectFinder<UStaticMesh> Mesh(Path);
		if (Mesh.Succeeded())
		{
			Keys->SetStaticMesh(Mesh.Object);
		}
		return Keys;
	};
	WhiteKeys = MakeKeys(TEXT("WhiteKeys"), TEXT("/Game/Art/Ships/Casino/SM_Casino_PianoKeyWhite.SM_Casino_PianoKeyWhite"));
	BlackKeys = MakeKeys(TEXT("BlackKeys"), TEXT("/Game/Art/Ships/Casino/SM_Casino_PianoKeyBlack.SM_Casino_PianoKeyBlack"));

	ConstructorHelpers::FObjectFinder<UStaticMesh> Baglama(TEXT("/Game/Art/DormIsland/SM_Dorm_Baglama.SM_Dorm_Baglama"));
	BaglamaMesh = Baglama.Succeeded() ? Baglama.Object : nullptr;

	Reach = CreateDefaultSubobject<USoundAttenuation>(TEXT("Reach"));
	Reach->Attenuation.bAttenuate = true;
	Reach->Attenuation.bSpatialize = true;
	Reach->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
	Reach->Attenuation.AttenuationShapeExtents = FVector(260.f, 0.f, 0.f);
	Reach->Attenuation.FalloffDistance = 2600.f;
}

void ARYInstrument::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARYInstrument, Kind);
	DOREPLIFETIME(ARYInstrument, Ship);
	DOREPLIFETIME(ARYInstrument, FitName);
	DOREPLIFETIME(ARYInstrument, Player);
	DOREPLIFETIME(ARYInstrument, Resting);
}

void ARYInstrument::SpawnBaglama(UWorld* World)
{
	if (!World)
	{
		return;
	}
	for (TActorIterator<ADormFixture> It(World); It; ++It)
	{
		if (It->GetType() != EDormFixture::Decor)
		{
			continue;
		}
		const FTransform At = InstrumentLocal::BaglamaHome * It->GetActorTransform();
		if (ARYInstrument* Made = World->SpawnActorDeferred<ARYInstrument>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Made->Kind = ERYInstrument::Baglama;
			Made->FinishSpawning(At);
		}
		return; // one bağlama in the dorm
	}
}

void ARYInstrument::SpawnPiano(AActor* InShip, FName InFit)
{
	UWorld* World = InShip ? InShip->GetWorld() : nullptr;
	if (!World || !InShip->HasAuthority())
	{
		return;
	}
	if (ARYInstrument* Made = World->SpawnActorDeferred<ARYInstrument>(StaticClass(), FTransform::Identity, InShip, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
	{
		Made->Kind = ERYInstrument::Piano;
		Made->Ship = InShip;
		Made->FitName = InFit;
		Made->FinishSpawning(FTransform::Identity);
	}
}

ARYInstrument* ARYInstrument::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<ARYInstrument>(Seat->GetOwner()) : nullptr;
}

ARYInstrument* ARYInstrument::PlayedBy(const ACH_Prisoner* Prisoner)
{
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	return Tactile ? Cast<ARYInstrument>(Tactile->GetActiveStation()) : nullptr;
}

bool ARYInstrument::InArms(const ACH_Prisoner* Prisoner)
{
	const ARYInstrument* Played = PlayedBy(Prisoner);
	return Played && Played->Kind == ERYInstrument::Baglama;
}

FVector ARYInstrument::GetSeatEye()
{
	return InstrumentLocal::PianoEye;
}

void ARYInstrument::BeginPlay()
{
	Super::BeginPlay();
	Home = GetActorTransform();
	Dress();
	OnRep_Resting(); // who joins later finds it where it lies
}

void ARYInstrument::OnRep_Kind()
{
	Dress();
}

void ARYInstrument::LoadSamples(const TCHAR* Name, int32 From, int32 To)
{
	Samples.Reset();
	for (int32 Note = From - 4; Note <= To + 4; ++Note) // whichever notes were recorded
	{
		const FString Asset = FString::Printf(TEXT("SFX_%s_%03d"), Name, Note);
		if (!FPackageName::DoesPackageExist(TEXT("/Game/Audio/Instruments/") + Asset))
		{
			continue; // silent until a real recording is there (the game has no computed sounds, G-345)
		}
		if (USoundBase* Sample = InstrumentLocal::Load<USoundBase>(FString::Printf(TEXT("/Game/Audio/Instruments/%s.%s"), *Asset, *Asset)))
		{
			Samples.Add(Note, Sample);
		}
	}
}

void ARYInstrument::Dress()
{
	if (Kind == ERYInstrument::Baglama)
	{
		Body->SetStaticMesh(BaglamaMesh);
		InView->SetStaticMesh(BaglamaMesh);
		UseBox->SetRelativeLocation(InstrumentLocal::BaglamaBoxAt);
		UseBox->SetBoxExtent(InstrumentLocal::BaglamaBox);
		UseBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		WhiteKeys->SetVisibility(false);
		BlackKeys->SetVisibility(false);
		LoadSamples(TEXT("Baglama"), BaglamaFirstNote, BaglamaFirstNote + Octave);
	}
	else
	{
		Body->SetStaticMesh(nullptr);
	}
}

bool ARYInstrument::GoAboard()
{
	if (Kind != ERYInstrument::Piano || Fit)
	{
		return true;
	}
	Voyage = IsValid(Ship) ? Ship->FindComponentByClass<UCOMP_BoatVoyage>() : nullptr;
	if (!Voyage || Voyage->GetNumBoatActors() == 0 || !Voyage->ShipFitsTable || FitName.IsNone())
	{
		return false; // a client: the ship has not said yet which one it is
	}
	const FRYShipFitRow* Row = Voyage->ShipFitsTable->FindRow<FRYShipFitRow>(FitName, TEXT("Instrument"), false);
	if (!Row || Row->PianoKeys.Num() == 0)
	{
		return false;
	}
	Fit = Row;
	const FVector Hull = Voyage->GetLeadBoatActor()->GetActorScale3D(); // the table is in the ship's own size, this actor is not scaled with it
	SeatPoint->SetRelativeLocationAndRotation(FVector(Fit->PianoSeat) * Hull, FRotator(0.f, Fit->PianoSeat.W, 0.f));

	// The keys lie in the row's order; the box that is looked at lies over all of them and reaches down to the stool
	FBox Over(ForceInit);
	const FQuat Lie(FRotator(0.f, Fit->PianoKeysYaw, 0.f));
	KeysShown.Reset();
	WhiteKeys->ClearInstances();
	BlackKeys->ClearInstances();
	for (const FVector4& Key : Fit->PianoKeys)
	{
		FKeyShown& Shown = KeysShown.AddDefaulted_GetRef();
		Shown.bBlack = Key.W > 0.5;
		Shown.Up = FTransform(Lie, FVector(Key) * Hull);
		Shown.Instance = (Shown.bBlack ? BlackKeys : WhiteKeys)->AddInstance(Shown.Up);
		Over += FVector(Key) * Hull;
	}
	Over += FVector(Fit->PianoSeat) * Hull + FVector(0.0, 0.0, 50.0);
	UseBox->SetRelativeLocationAndRotation(Over.GetCenter(), FRotator::ZeroRotator);
	UseBox->SetBoxExtent(Over.GetExtent() + FVector(14.0, 14.0, 18.0));
	UseBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);

	// The keyboard's keys go onto the middle of the piano's own: the lowest one is a C
	const int32 Lowest = Fit->PianoFirstNote;
	const int32 Highest = Lowest + Fit->PianoKeys.Num() - 1;
	int32 First = FMath::Clamp(PianoFirstNote, Lowest, FMath::Max(Lowest, Highest - Octave));
	First += (12 - First % 12) % 12;
	while (First + Octave > Highest && First - 12 >= Lowest)
	{
		First -= 12;
	}
	PianoFirstNote = First;
	LoadSamples(TEXT("Piano"), First, First + Octave);
	Voyage->AddPassenger(this, FTransform::Identity); // its origin is the hull's
	return true;
}

int32 ARYInstrument::FirstNote() const
{
	return Kind == ERYInstrument::Piano ? PianoFirstNote : BaglamaFirstNote;
}

FVector ARYInstrument::TactileAnchor() const
{
	if (Kind == ERYInstrument::Piano)
	{
		return SeatPoint->GetComponentLocation();
	}
	return IsValid(Player) ? Player->GetActorLocation() : GetActorLocation(); // it is in his arms
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void ARYInstrument::Interact_Implementation(AController* Interactor)
{
	// Who: the body of the one who pressed the key, on his feet, hands free, nobody else at it. How far: the server's own look hit this
	// thing (Server_TryInteract). How often: once somebody plays, nobody else gets it; the session keeps the rest.
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!HasAuthority() || !Tactile || Prisoner->IsTased() || Prisoner->IsHandsUp())
	{
		return;
	}
	if (Player == Prisoner)
	{
		Tactile->ServerEndSession(ERYTactileEndReason::Cancelled);
		return;
	}
	if (IsValid(Player))
	{
		InstrumentLocal::Tell(Prisoner, Kind == ERYInstrument::Piano ? TEXT("Piyanoda başkası var.") : TEXT("Bağlama başkasında."));
		return;
	}
	if (Prisoner->IsSeated() || Prisoner->IsGettingUp() || Prisoner->GetCharacterMovement()->IsSwimming() || Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish() || Tactile->GetActiveStation())
	{
		return;
	}
	if (Kind == ERYInstrument::Piano)
	{
		if (!Fit || !Voyage || !Voyage->IsDocked())
		{
			return;
		}
		Prisoner->SitInSeat(SeatPoint, ERYSeatPose::Stool);
		if (Prisoner->GetSeat() != SeatPoint)
		{
			return;
		}
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	Player = Prisoner;
	bStood = false;
	if (!Tactile->ServerBeginSession(this))
	{
		Free(Prisoner);
		return;
	}
	OnRep_Player();
	ForceNetUpdate();
}

void ARYInstrument::Free(ACH_Prisoner* Prisoner)
{
	if (Player != Prisoner)
	{
		return;
	}
	Player = nullptr;
	if (IsValid(Prisoner) && Prisoner->GetSeat() == SeatPoint)
	{
		const FTransform Seat = SeatPoint->GetComponentTransform();
		Prisoner->LeaveSeat();
		// Behind the stool, where he came from; beside it when something stands there
		const float HalfHeight = Prisoner->GetDefaultHalfHeight();
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(InstrumentStandUp), false, Prisoner);
		const FCollisionShape Shape = FCollisionShape::MakeCapsule(34.f, HalfHeight);
		for (const FVector2D& Spot : { FVector2D(-68.0, 0.0), FVector2D(-60.0, 45.0), FVector2D(-60.0, -45.0), FVector2D(0.0, 80.0), FVector2D(0.0, -80.0), FVector2D(-100.0, 0.0) })
		{
			const FVector Loc = Seat.TransformPositionNoScale(FVector(Spot.X, Spot.Y, HalfHeight + 4.0));
			if (!GetWorld()->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params)
				&& Prisoner->TeleportTo(Loc, FRotator(0.f, Seat.Rotator().Yaw, 0.f), false, true))
			{
				break;
			}
		}
		if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		Prisoner->ForceNetUpdate();
	}
	OnRep_Player();
	ForceNetUpdate();
}

void ARYInstrument::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	Prisoner = Prisoner ? Prisoner : Player.Get(); // no body any more: he left the game with it in his arms
	if (Player == Prisoner)
	{
		PutDown(Prisoner, Reason == ERYTactileEndReason::Cancelled);
	}
	Free(Prisoner);
}

// Where it goes is the server's own: his eyes and his feet as the server has them, its own traces; the client only says "down"
void ARYInstrument::PutDown(const ACH_Prisoner* Who, bool bWish)
{
	UWorld* World = GetWorld();
	if (Kind != ERYInstrument::Baglama || !World || World->bIsTearingDown)
	{
		return;
	}
	RestsOn = nullptr;
	FHitResult Hit;
	if (IsValid(Who))
	{
		const FVector Middle = Who->GetActorLocation();
		const double Yaw = Who->GetActorRotation().Yaw;
		if (bWish)
		{
			FVector From, To;
			Who->GetInteractionTrace(From, To);
			FCollisionQueryParams Params(SCENE_QUERY_STAT(InstrumentWish), false, this);
			Params.AddIgnoredActor(Who);
			const bool bHit = World->LineTraceSingleByChannel(Hit, From, To, ECC_WorldStatic, Params);
			if (bHit && Hit.ImpactNormal.Z > 0.7 && LayAt(Hit.ImpactPoint, Yaw, Who))
			{
				return;
			}
			if (bHit && FMath::Abs(Hit.ImpactNormal.Z) < 0.35 && LeanAt(Hit, Who))
			{
				return;
			}
			// before the thing he looks at, or below where he looks
			const FVector Over = bHit ? Hit.ImpactPoint + Hit.ImpactNormal * 30.0 : From + (To - From).GetSafeNormal2D() * 120.0;
			if (GroundBelow(Over, 300.0, Who, Hit) && LayAt(Hit.ImpactPoint, Yaw, Who))
			{
				return;
			}
		}
		FCollisionQueryParams Params(SCENE_QUERY_STAT(InstrumentFeet), false, this);
		Params.AddIgnoredActor(Who);
		for (const double Turn : { 0.0, 50.0, -50.0, 100.0, -100.0, 180.0 })
		{
			const FVector Over = Middle + FRotator(0.0, Yaw + Turn, 0.0).Vector() * 62.0;
			if (!World->LineTraceTestByChannel(Middle, Over, ECC_WorldStatic, Params) && GroundBelow(Over, 260.0, Who, Hit) && LayAt(Hit.ImpactPoint, Yaw + Turn, Who))
			{
				return;
			}
		}
		if (GroundBelow(Middle, 260.0, Who, Hit) && LayAt(Hit.ImpactPoint, Yaw, Who, true))
		{
			return;
		}
	}
	if (bStood && GroundBelow(LastFeet + FVector(0.0, 0.0, 40.0), 120.0, Who, Hit) && LayAt(Hit.ImpactPoint, 0.0, Who, true))
	{
		return; // he fell into the sea with it
	}
	Rest(Home, nullptr, Who);
}

bool ARYInstrument::GroundBelow(const FVector& From, double Down, const AActor* Who, FHitResult& Out) const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(InstrumentGround), false, this);
	Params.AddIgnoredActor(Who);
	return GetWorld()->LineTraceSingleByChannel(Out, From, From - FVector(0.0, 0.0, Down), ECC_WorldStatic, Params) && !Out.bStartPenetrating && Out.ImpactNormal.Z > 0.7
		&& !Cast<APawn>(Out.GetActor()) && !USeaWaterLibrary::IsPointInWater(this, Out.ImpactPoint + FVector(0.0, 0.0, 3.0));
}

bool ARYInstrument::LayAt(const FVector& Ground, double LookYaw, const AActor* Who, bool bUnderHim)
{
	using namespace InstrumentLocal;
	for (const double Turn : { -90.0, 90.0, -45.0, 45.0, 0.0, 180.0, 135.0, -135.0 }) // the neck to his left, as he had it
	{
		const FVector Along = FRotator(0.0, LookYaw + Turn, 0.0).Vector();
		const FVector Up(0.0, 0.0, 45.0);
		FHitResult Bowl, Head;
		if (!GroundBelow(Ground + Along * (BowlAlong - MiddleAlong) + Up, 90.0, Who, Bowl) || !GroundBelow(Ground + Along * (HeadAlong - MiddleAlong) + Up, 90.0, Who, Head)
			|| FMath::Abs(Bowl.ImpactPoint.Z - Head.ImpactPoint.Z) > 28.0)
		{
			continue;
		}
		const FVector A = Bowl.ImpactPoint + Bowl.ImpactNormal * BowlDeep, B = Head.ImpactPoint + Head.ImpactNormal * HeadDeep;
		const FVector Neck = (B - A).GetSafeNormal();
		if (Rest(FTransform(FRotationMatrix::MakeFromZX(Neck, FVector::UpVector).ToQuat(), A - Neck * BowlAlong), Bowl.GetComponent(), bUnderHim ? Who : nullptr))
		{
			return true;
		}
	}
	return false;
}

bool ARYInstrument::LeanAt(const FHitResult& Wall, const AActor* Who)
{
	using namespace InstrumentLocal;
	constexpr double Slope = 0.2; // the sine of how far it leans
	const FVector Out = Wall.ImpactNormal.GetSafeNormal2D();
	const double Off = HeadAlong * Slope + HeadDeep + 0.4;
	FHitResult Floor, Back;
	if (Cast<APawn>(Wall.GetActor()) || !GroundBelow(Wall.ImpactPoint + Out * Off + FVector(0.0, 0.0, 5.0), 260.0, Who, Floor))
	{
		return false;
	}
	// The wall is there behind its head too, just as far away
	FCollisionQueryParams Params(SCENE_QUERY_STAT(InstrumentWall), false, this);
	Params.AddIgnoredActor(Who);
	const FVector High = Floor.ImpactPoint + FVector(0.0, 0.0, HeadAlong * 0.97);
	if (!GetWorld()->LineTraceSingleByChannel(Back, High, High - Out * (Off + 6.0), ECC_WorldStatic, Params) || FMath::Abs(Back.Distance - Off) > 4.0)
	{
		return false;
	}
	const FVector Neck = (FVector::UpVector * FMath::Sqrt(1.0 - Slope * Slope) - Out * Slope).GetSafeNormal();
	return Rest(FTransform(FRotationMatrix::MakeFromZX(Neck, Out).ToQuat(), Floor.ImpactPoint + Out * (Off - Back.Distance) + FVector(0.0, 0.0, 1.5)), Floor.GetComponent(), nullptr);
}

bool ARYInstrument::Rest(const FTransform& At, UPrimitiveComponent* On, const AActor* Who)
{
	if (On) // home is always free
	{
		FCollisionQueryParams Params(SCENE_QUERY_STAT(InstrumentRoom), false, this);
		Params.AddIgnoredActor(Who);
		const FVector Room = At.TransformPositionNoScale(FVector(4.0, 0.0, 58.0));
		if (GetWorld()->OverlapBlockingTestByChannel(Room, At.GetRotation(), ECC_WorldStatic, FCollisionShape::MakeBox(FVector(3.0, 9.0, 50.0)), Params))
		{
			return false;
		}
	}
	RestsOn = On;
	RestsOnAt = On ? On->GetComponentLocation() : FVector::ZeroVector;
	Resting.At = At.GetLocation();
	Resting.Turn = At.Rotator();
	Resting.bSet = true;
	OnRep_Resting();
	ForceNetUpdate();
	return true;
}

void ARYInstrument::OnRep_Resting()
{
	if (Resting.bSet && Kind == ERYInstrument::Baglama)
	{
		SetActorLocationAndRotation(Resting.At, Resting.Turn);
	}
}

void ARYInstrument::CheckRest()
{
	if (!RestsOnAt.IsZero() && (!RestsOn.IsValid() || !RestsOn->IsCollisionEnabled() || FVector::DistSquared(RestsOn->GetComponentLocation(), RestsOnAt) > 9.0))
	{
		FHitResult Hit;
		RestsOnAt = FVector::ZeroVector;
		if (!GroundBelow(GetActorLocation() + FVector(0.0, 0.0, 30.0), 1200.0, nullptr, Hit) || !LayAt(Hit.ImpactPoint, GetActorRotation().Yaw, nullptr))
		{
			Rest(Home, nullptr, nullptr);
		}
	}
}

void ARYInstrument::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	// Who, how far and how often: the session has checked them (URYTactileComponent::Server_StationChoice). Here: is it a note at all
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Prisoner || Prisoner != Player || Choice < 0 || Choice >= NumNotes)
	{
		return;
	}
	Multicast_Note(static_cast<uint8>(Choice));
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

void ARYInstrument::Multicast_Note_Implementation(uint8 Note)
{
	const ACH_Prisoner* Local = InstrumentLocal::LocalPrisoner(GetWorld());
	if (Local && Local == Player && Local->IsLocallyControlled())
	{
		return; // he heard it when he pressed the key
	}
	Sound(Note);
}

void ARYInstrument::Sound(int32 Note)
{
	if (Note < 0 || Note >= NumNotes || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	++NotesHeard;
	const int32 Midi = FirstNote() + InstrumentLocal::Notes()[Note].Step;
	int32 Near = MIN_int32 / 2;
	for (const TPair<int32, TObjectPtr<USoundBase>>& Recorded : Samples)
	{
		if (FMath::Abs(Recorded.Key - Midi) < FMath::Abs(Near - Midi))
		{
			Near = Recorded.Key; // the nearest recording, played a little faster or slower
		}
	}
	const TObjectPtr<USoundBase>* Sample = Samples.Find(Near);
	const FVector At = Kind == ERYInstrument::Piano ? UseBox->GetComponentLocation() : Body->GetComponentLocation();
	if (Sample && *Sample)
	{
		UGameplayStatics::PlaySoundAtLocation(this, *Sample, At, Volume, FMath::Pow(2.f, (Midi - Near) / 12.f), 0.f, Reach);
	}
	LastNote = Note;
	LastNoteAt = GetWorld()->GetTimeSeconds();
	StrikeWants = -StrikeWants; // down, up, down ..
	HandDown[Note < NumNotes / 2 ? FRYHandRig::Left : FRYHandRig::Right] = 1.f;
	if (Kind == ERYInstrument::Piano && Fit)
	{
		const int32 Key = Midi - Fit->PianoFirstNote;
		if (KeysShown.IsValidIndex(Key))
		{
			KeysShown[Key].DownAt = GetWorld()->GetTimeSeconds();
		}
	}
}

void ARYInstrument::LocalPlay(int32 Note)
{
	ACH_Prisoner* Prisoner = InstrumentLocal::LocalPrisoner(GetWorld());
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!Tactile || Tactile->GetActiveStation() != this || Note < 0 || Note >= NumNotes)
	{
		return;
	}
	Sound(Note);
	Tactile->LocalSendChoice(this, Note);
}

bool ARYInstrument::HandleKey(const APlayerController* PC, const FKey& Key, EInputEvent Event)
{
	const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	ARYInstrument* Played = PlayedBy(Prisoner);
	static const TSet<FKey> Games = { EKeys::Escape, EKeys::Tilde, EKeys::Enter, EKeys::F1, EKeys::F2, EKeys::F3, EKeys::F4, EKeys::F5, EKeys::F6, EKeys::F7, EKeys::F8, EKeys::F9,
		EKeys::F10, EKeys::F11, EKeys::F12 };
	if (!Played || Event == IE_Released || Key.IsMouseButton() || Key.IsAxis1D() || Key.IsAxis2D() || Key.IsAxis3D() || Key.IsGamepadKey() || Games.Contains(Key))
	{
		return false; // the mouse looks around, Esc ends it as everywhere; a key that was down before he began has to come up again
	}
	const FKey Meaning = RYKeys::Meant(Key);
	const bool bPiano = Played->Kind == ERYInstrument::Piano;
	if (!bPiano)
	{
		// G-358: with it in his arms he walks, looks about and opens doors; only what needs his hands stays shut
		static const TSet<FKey> Hands = { EKeys::F, EKeys::G, EKeys::R, EKeys::X, EKeys::H, EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Zero };
		const bool bNote = InstrumentLocal::Notes().ContainsByPredicate([&Key](const InstrumentLocal::FNote& N) { return N.Key == Key; });
		if (PC->bShowMouseCursor || (!bNote && Meaning != RYUseKeys::DropKey() && !Hands.Contains(Meaning)))
		{
			return false;
		}
	}
	if (Meaning == (bPiano ? RYUseKeys::KeyOf(ERYUse::Ride) : RYUseKeys::DropKey()))
	{
		if (Event == IE_Pressed)
		{
			Prisoner->GetTactileComponent()->LocalRequestEnd();
		}
		return true;
	}
	if (Event == IE_Pressed)
	{
		const int32 Note = InstrumentLocal::Notes().IndexOfByPredicate([&Key](const InstrumentLocal::FNote& N) { return N.Key == Key; });
		if (Note != INDEX_NONE)
		{
			Played->LocalPlay(Note);
		}
	}
	return true; // the key does not do what it does elsewhere
}

void ARYInstrument::OnRep_Player()
{
	PlaceBody();
}

void ARYInstrument::PlaceBody()
{
	ACH_Prisoner* Holder = IsValid(Player) ? Player.Get() : nullptr;
	const bool bNew = BodyOn.Get() != Holder;
	BodyOn = Holder;
	if (Kind != ERYInstrument::Baglama)
	{
		if (bNew && Holder && Holder->IsLocallyControlled() && Holder->GetController())
		{
			FRotator View = Holder->GetController()->GetControlRotation(); // at the keys and his hands
			View.Pitch = PianoLook;
			Holder->GetController()->SetControlRotation(View);
		}
		return;
	}
	USceneComponent* Eyes = Holder && Holder->IsLocallyControlled() && !Holder->IsThirdPerson() ? static_cast<USceneComponent*>(InstrumentLocal::EyesOf(Holder)) : nullptr;
	bBodyInView = Eyes != nullptr;
	Body->SetVisibleInSceneCaptureOnly(bBodyInView); // he himself sees the one before his eyes, the mirror the one in his arms
	InView->SetVisibility(bBodyInView);
	const FAttachmentTransformRules Snap(EAttachmentRule::SnapToTarget, EAttachmentRule::SnapToTarget, EAttachmentRule::KeepWorld, false);
	InView->AttachToComponent(Eyes ? Eyes : Root.Get(), Snap);
	if (bNew)
	{
		Lean = FTransform::Identity;
	}
	if (!Holder)
	{
		Body->AttachToComponent(Root, Snap);
		Body->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
		UseBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		return;
	}
	UseBox->SetCollisionEnabled(ECollisionEnabled::NoCollision); // nobody takes it out of his arms
	Body->AttachToComponent(Holder->GetMesh(), Snap);
	AddTickPrerequisiteComponent(Holder->GetMesh()); // it follows the chest of the same frame as his hands
}

FTransform ARYInstrument::HeldInMesh() const
{
	const FTransform Mesh(Player->GetBaseRotationOffset(), Player->GetBaseTranslationOffset());
	return HeldAt(false).GetRelativeTransform(Mesh) * Lean;
}

void ARYInstrument::FollowBody(float DeltaSeconds)
{
	const USkeletalMeshComponent* Mesh = IsValid(Player) ? Player->GetMesh() : nullptr;
	const int32 Chest = Mesh && Hands.IsValid() ? Mesh->GetBoneIndex(TEXT("Spine2")) : INDEX_NONE;
	if (!Hands.Ref.IsValidIndex(Chest))
	{
		return;
	}
	FTransform Rests = Hands.Ref[Chest], Now = Mesh->GetSocketTransform(TEXT("Spine2"), RTS_Component);
	Rests.SetScale3D(FVector::OneVector);
	Now.SetScale3D(FVector::OneVector);
	const FTransform Moved = Rests.Inverse() * Now;
	const double Part = 1.0 - FMath::Exp(-22.0 * DeltaSeconds);
	Lean = FTransform(FQuat::Slerp(Lean.GetRotation(), Moved.GetRotation(), Part).GetNormalized(), FMath::Lerp(Lean.GetLocation(), Moved.GetLocation(), Part));

	// Own view: it swings a little with his steps, the hands with it
	const double Speed = Player->GetVelocity().Size2D();
	const double Much = FMath::Clamp(Speed / 400.0, 0.0, 1.5) * (Player->GetCharacterMovement()->IsMovingOnGround() ? 1.0 : 0.0);
	StepPhase = FMath::Fmod(StepPhase + Speed * DeltaSeconds * UE_DOUBLE_TWO_PI / 170.0, UE_DOUBLE_TWO_PI);
	Sway = FMath::VInterpTo(Sway, FVector(0.0, 0.9 * FMath::Sin(StepPhase), -0.7 + 0.7 * FMath::Cos(2.0 * StepPhase)) * Much, DeltaSeconds, 14.f);
}

FTransform ARYInstrument::HeldAt(bool bOwnView) const
{
	if (bOwnView)
	{
		return FTransform(FRotationMatrix::MakeFromZX(ViewNeck.GetSafeNormal(), ViewFace).ToQuat(), ViewAt + Sway);
	}
	FVector At = ArmsAt;
	if (const UCOMP_Avatar* Avatar = IsValid(Player) ? Player->GetAvatarComponent() : nullptr)
	{
		const FVector3f Shape = Avatar->GetBodyShape(); // it lies on a big belly, not in it
		At.X += 10.5 * FMath::Max(0.f, Shape.X) + 10.0 * Shape.Y + 1.5 * Shape.Z;
	}
	return FTransform(FRotationMatrix::MakeFromZX(ArmsNeck.GetSafeNormal(), ArmsFace).ToQuat(), At);
}

void ARYInstrument::MoveHands(float DeltaSeconds)
{
	if (!IsValid(Player))
	{
		return;
	}
	if (!Hands.IsValid() && Player->GetMesh() && Player->GetMesh()->GetSkeletalMeshAsset())
	{
		Hands.Init(Player->GetMesh()->GetSkeletalMeshAsset()->GetRefSkeleton());
	}
	if (Kind == ERYInstrument::Baglama)
	{
		if (Hands.IsValid())
		{
			// The finger of the note lies on its fret, whichever finger it is
			const int32 Finger = LastNote % 4;
			const double Wants = InstrumentLocal::FretAt(InstrumentLocal::Frets[Finger]) - Hands.TipAlong(FRYHandRig::Left, ERYHandPose::FretDown, Finger + 1);
			const double String = LastNote < 4 ? InstrumentLocal::StringY : -InstrumentLocal::StringY;
			NeckAt = NeckAt > 1.0 ? FMath::FInterpTo(NeckAt, Wants, static_cast<double>(DeltaSeconds), 26.0) : Wants;
			StringAt = FMath::FInterpTo(StringAt, String, static_cast<double>(DeltaSeconds), 26.0);
		}
		StrikeSide = FMath::FInterpTo(StrikeSide, StrikeWants, static_cast<double>(DeltaSeconds), 20.0);
		return;
	}
	// The hand that does not play waits further out, so that the two are never in each other's way
	const bool bLeft = LastNote < NumNotes / 2;
	const double Step = InstrumentLocal::Notes()[LastNote].Step;
	const double Wants[2] = { bLeft ? Step : -3.0, bLeft ? 15.0 : Step };
	for (int32 Side = 0; Side < 2; ++Side)
	{
		HandDown[Side] = FMath::Max(0.f, HandDown[Side] - DeltaSeconds * 6.f);
		HandKey[Side] = FMath::FInterpTo(HandKey[Side], Wants[Side], static_cast<double>(DeltaSeconds), 18.0);
	}
}

bool ARYInstrument::FillHands(const FTransform& Space, bool bOwnView, FRYHandAt (&Out)[2]) const
{
	if (!IsValid(Player))
	{
		return false;
	}
	if (Kind == ERYInstrument::Baglama)
	{
		const FTransform In = bOwnView ? HeldAt(true) : (HeldInMesh() * Player->GetMesh()->GetComponentTransform()).GetRelativeTransform(Space);
		const FVector Neck = In.GetUnitAxis(EAxis::Z), Face = In.GetUnitAxis(EAxis::X), Up = In.GetUnitAxis(EAxis::Y);
		// Left: the neck lies between the thumb and the four fingers; the one of the note presses its string down
		FRYHandAt& Left = Out[FRYHandRig::Left];
		Left.Thing = FTransform(FRotationMatrix::MakeFromZX(Neck, Face).ToQuat(), In.TransformPositionNoScale(FVector(InstrumentLocal::NeckMiddle, StringAt, NeckAt)));
		Left.Fingers = ERYHandPose::Fret;
		if (GetWorld()->GetTimeSeconds() - LastNoteAt < FingerDownSeconds)
		{
			Left.Fingers = FRYFingers(ERYHandPose::Fret, ERYHandPose::FretDown, 1.f);
			Left.Fingers.Only = LastNote % 4 + 1;
		}
		// Right: from the outside over the bowl, the fingertips on the strings, once down and once up
		FRYHandAt& Right = Out[FRYHandRig::Right];
		const FVector Thumb = (Up + Neck * (StrikeLean + 0.18 * StrikeSide)).GetSafeNormal();
		Right.Thing = FTransform(FRotationMatrix::MakeFromZX(Thumb, -Face).ToQuat(), In.TransformPositionNoScale(FVector(StrikeAt.Y, StrikeAcross * StrikeSide, StrikeAt.X)));
		Right.Fingers = ERYHandPose::Pinch;
		return true;
	}
	if (!Fit || KeysShown.Num() == 0)
	{
		return false;
	}
	const FTransform Hull = GetActorTransform();
	const FVector ToHim = FRotator(0.f, Fit->PianoKeysYaw, 0.f).RotateVector(FVector::ForwardVector);
	const FVector HisRight = FRotator(0.f, Fit->PianoSeat.W, 0.f).RotateVector(FVector::RightVector);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const double Key = FMath::Clamp(HandKey[Side] + PianoFirstNote - Fit->PianoFirstNote, 0.0, KeysShown.Num() - 1.0);
		const int32 Low = FMath::FloorToInt(Key);
		FVector At = FMath::Lerp(KeysShown[Low].Up.GetLocation(), KeysShown[FMath::Min(Low + 1, KeysShown.Num() - 1)].Up.GetLocation(), Key - Low);
		At.Z = KeysShown[Low].bBlack ? At.Z - 1.3 : At.Z;
		At += HisRight * (Side == FRYHandRig::Left ? -4.0 : 4.0); // the thumbs do not go through each other
		At += ToHim * KeyHand.X + FVector(0.0, 0.0, KeyHand.Y - 1.5 * HandDown[Side]);
		const FVector Thumb = Space.InverseTransformVectorNoScale(Hull.TransformVectorNoScale(Side == FRYHandRig::Left ? HisRight : -HisRight));
		const FVector Palm = Space.InverseTransformVectorNoScale(FVector::DownVector);
		const double Mirror = Side == FRYHandRig::Left ? 1.0 : -1.0;
		const FRotator Own(KeyHandTurn.Pitch, KeyHandTurn.Yaw * Mirror, KeyHandTurn.Roll * Mirror);
		Out[Side].Thing = FTransform(FRotationMatrix::MakeFromXZ(Palm, Thumb).ToQuat() * Own.Quaternion(), Space.InverseTransformPosition(Hull.TransformPositionNoScale(At)));
		Out[Side].Fingers = ERYHandPose::Claw;
	}
	return true;
}

void ARYInstrument::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!GoAboard())
	{
		return;
	}
	if (HasAuthority() && Player && (!IsValid(Player) || PlayedBy(Player) != this))
	{
		PutDown(IsValid(Player) ? Player.Get() : nullptr, false);
		Free(Player); // the session ended without telling (he left the game)
	}
	if (HasAuthority() && Kind == ERYInstrument::Baglama)
	{
		if (IsValid(Player))
		{
			const UCharacterMovementComponent* Move = Player->GetCharacterMovement();
			if (Move->IsMovingOnGround())
			{
				LastFeet = Player->GetActorLocation() - FVector(0.0, 0.0, Player->GetSimpleCollisionHalfHeight());
				bStood = true;
			}
			if (Player->IsHandsUp() || Player->IsGettingUp() || Player->IsSeated() || Move->IsSwimming())
			{
				Player->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Interrupted); // he needs his hands
			}
		}
		else if ((RestTimer -= DeltaSeconds) <= 0.f)
		{
			RestTimer = 0.5f;
			CheckRest();
		}
	}
	if (HasAuthority() && IsValid(Player) && Kind == ERYInstrument::Piano && Voyage && !Voyage->IsDocked())
	{
		Player->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Interrupted); // nobody sails away at the piano
	}
	if (BodyOn.Get() != (IsValid(Player) ? Player.Get() : nullptr) || (BodyOn.IsValid() && bBodyInView != (Player->IsLocallyControlled() && !Player->IsThirdPerson())))
	{
		PlaceBody();
	}
	MoveHands(DeltaSeconds);
	if (Kind == ERYInstrument::Baglama && BodyOn.IsValid())
	{
		const FTransform At = HeldInMesh();
		Body->SetRelativeLocationAndRotation(At.GetLocation(), At.GetRotation());
		if (bBodyInView)
		{
			const FTransform View = HeldAt(true);
			InView->SetRelativeLocationAndRotation(View.GetLocation(), View.GetRotation());
		}
		FollowBody(DeltaSeconds);
	}
	if (IsValid(Player) && Player->IsLocallyControlled() && !Player->IsThirdPerson())
	{
		URYFirstPersonHands* Own = Player->GetFirstPersonHands();
		const UCameraComponent* Eyes = InstrumentLocal::EyesOf(Player);
		FRYHandAt At[2];
		if (Own && Eyes && FillHands(Eyes->GetComponentTransform(), true, At))
		{
			Own->HoldSmall(FRYHandRig::Left, At[0].Fingers, At[0].Thing, true);
			Own->HoldSmall(FRYHandRig::Right, At[1].Fingers, At[1].Thing, true);
		}
	}
	if (Kind == ERYInstrument::Piano)
	{
		const double Now = GetWorld()->GetTimeSeconds();
		bool bWhite = false, bBlack = false;
		for (FKeyShown& Key : KeysShown)
		{
			const bool bDown = Now - Key.DownAt < KeyDownSeconds;
			if (bDown == Key.bDown)
			{
				continue;
			}
			Key.bDown = bDown;
			FTransform Pose = Key.Up;
			if (bDown)
			{
				Pose.SetRotation(Key.Up.GetRotation() * FQuat(FRotator(-KeyDownDegrees, 0.f, 0.f)));
			}
			(Key.bBlack ? BlackKeys : WhiteKeys)->UpdateInstanceTransform(Key.Instance, Pose, false, false, true);
			(Key.bBlack ? bBlack : bWhite) = true;
		}
		if (bWhite)
		{
			WhiteKeys->MarkRenderStateDirty();
		}
		if (bBlack)
		{
			BlackKeys->MarkRenderStateDirty();
		}
	}
}

// =====================================================================================================================
// What is said about it
// =====================================================================================================================

ERYUse ARYInstrument::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Kind == ERYInstrument::Piano ? ERYUse::Ride : ERYUse::Take;
}

ERYHandGesture ARYInstrument::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Kind == ERYInstrument::Piano ? ERYHandGesture::None : ERYHandGesture::Grab;
}

bool ARYInstrument::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	OutPlace = UseBox->GetComponentLocation() + FVector(0.0, 0.0, Kind == ERYInstrument::Piano ? 20.0 : 0.0);
	return true;
}

FText ARYInstrument::GetInteractPrompt_Implementation() const
{
	if (IsValid(Player))
	{
		return FText::FromString(Kind == ERYInstrument::Piano ? TEXT("Piyanoda Başkası Var") : TEXT("Bağlama Başkasında"));
	}
	if (Kind == ERYInstrument::Piano)
	{
		return Voyage && Voyage->IsDocked() ? RYUseKeys::Line(ERYUse::Ride, TEXT("Piyano Çal")) : FText::GetEmpty();
	}
	return RYUseKeys::Line(ERYUse::Take, TEXT("Bağlamayı Al ve Çal"));
}

bool ARYInstrument::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	Out.Title = Kind == ERYInstrument::Piano ? INVTEXT("PİYANO") : INVTEXT("BAĞLAMA");
	Out.bThin = true;
	for (int32 i = 0; i < NumNotes; ++i)
	{
		Out.Controls.Add(FRYTactileHudControl(FText::AsNumber(i + 1), FText::FromString(InstrumentLocal::Notes()[i].Name)));
	}
	const bool bPiano = Kind == ERYInstrument::Piano;
	Out.Controls.Add(FRYTactileHudControl(FText::FromString((bPiano ? RYUseKeys::KeyOf(ERYUse::Ride) : RYUseKeys::DropKey()).GetFName().ToString()), bPiano ? INVTEXT("Kalk") : INVTEXT("Bırak")));
	return true;
}
