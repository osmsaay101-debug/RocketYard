#include "Activities/DormFixture.h"

#include "Animation/RYRagdoll.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/COMP_PrisonerTools.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// The furniture's own space (cm), as the meshes were built
	const FVector BedSeat(0.f, 0.f, 0.f);
	const FVector BedEye(-44.6f, 0.f, 106.f);
	const FVector ToiletSeat(0.f, 0.f, 0.f);
	const FVector ToiletEye(60.f, 0.f, 116.f);
	constexpr float ToiletFrontYaw = 0.f;
	const FVector TapSpout(21.5f, 0.f, 102.5f);

	// The lamp hangs from the steel beam this far above the cell's floor; the cord hangs beside it
	constexpr float LampTop = 343.f;
	const FVector CordTop(-30.f, 0.f, -3.f);
	constexpr float CordLength = 150.f;

	template <typename T>
	T* FindAsset(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<T> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}
}

ADormFixture::ADormFixture()
{
	bReplicates = true;
	SetNetUpdateFrequency(4.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // only while somebody is on it (server)
	PrimaryActorTick.TickInterval = 0.15f;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	InteractBox->SetupAttachment(Root);
	InteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractBox->SetCanEverAffectNavigation(false);

	SeatPoint = CreateDefaultSubobject<USceneComponent>(TEXT("SeatPoint"));
	SeatPoint->SetupAttachment(Root);

	auto MakeMesh = [this](const TCHAR* Name)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Root);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		return C;
	};
	Mesh = MakeMesh(TEXT("Mesh"));
	CordMesh = MakeMesh(TEXT("CordMesh"));
	CordMesh->SetCastShadow(false);

	NearSound = CreateDefaultSubobject<USoundAttenuation>(TEXT("NearSound"));
	NearSound->Attenuation.bAttenuate = true;
	NearSound->Attenuation.bSpatialize = true;
	NearSound->Attenuation.AttenuationShapeExtents = FVector(150.f);
	NearSound->Attenuation.FalloffDistance = 1400.f;

	WaterMesh = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_TapWater.SM_Dorm_TapWater"));
	LampMesh = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_CellLamp.SM_Dorm_CellLamp"));
	LampCordMesh = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_CellLampCord.SM_Dorm_CellLampCord"));
	DecorMesh = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_CellDecor.SM_Dorm_CellDecor"));

	WaterLoop = FindAsset<USoundBase>(TEXT("/Game/Audio/Dorm/SFX_Dorm_TapRun_Loop.SFX_Dorm_TapRun_Loop"));
	auto AddSound = [](TArray<TObjectPtr<USoundBase>>& To, const TCHAR* Path)
	{
		if (USoundBase* S = FindAsset<USoundBase>(Path))
		{
			To.Add(S);
		}
	};
	AddSound(Creaks, TEXT("/Game/Audio/Dorm/SFX_Dorm_BedCreak_01.SFX_Dorm_BedCreak_01"));
	AddSound(Creaks, TEXT("/Game/Audio/Dorm/SFX_Dorm_BedCreak_02.SFX_Dorm_BedCreak_02"));
	AddSound(Plops, TEXT("/Game/Audio/Dorm/SFX_Dorm_ToiletPlop_01.SFX_Dorm_ToiletPlop_01"));
	AddSound(Plops, TEXT("/Game/Audio/Dorm/SFX_Dorm_ToiletPlop_02.SFX_Dorm_ToiletPlop_02"));
	AddSound(Farts, TEXT("/Game/Audio/Dorm/SFX_Dorm_Fart_01.SFX_Dorm_Fart_01"));
	AddSound(Farts, TEXT("/Game/Audio/Dorm/SFX_Dorm_Fart_02.SFX_Dorm_Fart_02"));
	AddSound(Farts, TEXT("/Game/Audio/Dorm/SFX_Dorm_Fart_03.SFX_Dorm_Fart_03"));
	AddSound(Squeaks, TEXT("/Game/Audio/Dorm/SFX_Dorm_TapSqueak.SFX_Dorm_TapSqueak"));
	AddSound(Papers, TEXT("/Game/Audio/Dorm/SFX_Dorm_PaperRoll.SFX_Dorm_PaperRoll"));
	AddSound(Clicks, TEXT("/Game/Audio/Dorm/SFX_Dorm_LampClick.SFX_Dorm_LampClick"));
}

void ADormFixture::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(ADormFixture, Type, COND_InitialOnly);
	DOREPLIFETIME(ADormFixture, bOn);
	DOREPLIFETIME(ADormFixture, Occupant);
}

// ---------------------------------------------------------------------------------------------------------------------
// Placing

void ADormFixture::SpawnForCellblock(UWorld* World)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return;
	}
	auto Put = [World](EDormFixture What, const FTransform& At, bool bStartOn = false)
	{
		if (ADormFixture* F = World->SpawnActorDeferred<ADormFixture>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			F->Type = What;
			F->bOn = bStartOn;
			F->FinishSpawning(At);
		}
	};

	// Collected first: spawning while iterating the actors would walk over the new ones
	struct FPiece { FName Mesh; FTransform At; };
	TArray<FPiece> Pieces;
	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		const UStaticMeshComponent* C = It->GetStaticMeshComponent();
		const UStaticMesh* M = C ? C->GetStaticMesh() : nullptr;
		if (M)
		{
			Pieces.Add({ M->GetFName(), It->GetActorTransform() });
		}
	}
	const FPiece* Block = Pieces.FindByPredicate([](const FPiece& P) { return P.Mesh == FName(TEXT("SM_Dorm_Cellblock")); });
	if (!Block)
	{
		return; // a test map without the dorm
	}
	const FTransform House(Block->At.GetRotation(), Block->At.GetLocation());
	Put(EDormFixture::Decor, House);

	for (const FPiece& P : Pieces)
	{
		const FVector L = House.InverseTransformPosition(P.At.GetLocation());
		if (FMath::Abs(L.X) > 880.f || FMath::Abs(L.Y) > 540.f || FMath::Abs(L.Z) > 300.f)
		{
			continue; // the same furniture elsewhere on the islands stays furniture
		}
		const FTransform At(P.At.GetRotation(), P.At.GetLocation());
		if (P.Mesh == FName(TEXT("SM_PrisonBed")))
		{
			Put(EDormFixture::Bed, At);
			// a bed stands 112 cm into its cell and against the outer wall: the lamp goes over the cell's middle
			const FVector Lamp(L.X + 88.f, FMath::Sign(L.Y) * 320.f, LampTop);
			Put(EDormFixture::Lamp, FTransform(House.GetRotation(), House.TransformPosition(Lamp)), true);
		}
		else if (P.Mesh == FName(TEXT("SM_Toilet_Chair")))
		{
			Put(EDormFixture::Toilet, At);
		}
		else if (P.Mesh == FName(TEXT("SM_PrisonSinkMirror")))
		{
			Put(EDormFixture::Sink, At);
		}
		else if (P.Mesh == FName(TEXT("SM_WallTPDispenser")))
		{
			Put(EDormFixture::Paper, At);
		}
	}
}

void ADormFixture::BeginPlay()
{
	Super::BeginPlay();
	ApplyType();
	ApplyOn();
}

void ADormFixture::OnRep_Type()
{
	if (HasActorBegunPlay())
	{
		bTypeApplied = false;
		ApplyType();
		ApplyOn();
	}
}

void ADormFixture::ApplyType()
{
	if (bTypeApplied)
	{
		return;
	}
	bTypeApplied = true;
	// The boxes stay low: guards look for prisoners along the same trace channel
	auto SetBox = [this](const FVector& Center, const FVector& Half)
	{
		InteractBox->SetRelativeLocation(Center);
		InteractBox->SetBoxExtent(Half);
	};
	switch (Type)
	{
	case EDormFixture::Bed:
		SetBox(FVector(0.f, 0.f, 36.f), FVector(98.f, 46.f, 34.f));
		SeatPoint->SetRelativeLocation(BedSeat);
		break;
	case EDormFixture::Toilet:
		SetBox(FVector(0.f, 0.f, 36.f), FVector(32.f, 32.f, 36.f));
		SeatPoint->SetRelativeLocationAndRotation(ToiletSeat, FRotator(0.f, ToiletFrontYaw, 0.f));
		break;
	case EDormFixture::Sink:
		SetBox(FVector(TapSpout.X, TapSpout.Y, 88.f), FVector(27.f, 30.f, 22.f));
		Mesh->SetStaticMesh(WaterMesh);
		Mesh->SetRelativeLocation(TapSpout);
		Mesh->SetCastShadow(false);
		Mesh->SetCullDistance(2500.f);
		break;
	case EDormFixture::Paper:
		SetBox(FVector(16.f, 0.f, 72.f), FVector(13.f, 15.f, 14.f)); // the piece's origin is on the floor
		break;
	case EDormFixture::Lamp:
	{
		SetBox(CordTop - FVector(0.f, 0.f, CordLength - 8.f), FVector(12.f, 12.f, 22.f));
		Mesh->SetStaticMesh(LampMesh);
		Mesh->SetCullDistance(4000.f);
		CordMesh->SetStaticMesh(LampCordMesh);
		CordMesh->SetRelativeLocation(CordTop);
		CordMesh->SetCullDistance(2000.f);
		const int32 Bulb = Mesh->GetMaterialIndex(TEXT("Bulb"));
		if (Bulb != INDEX_NONE)
		{
			BulbMaterial = Mesh->CreateDynamicMaterialInstance(Bulb);
		}
		if (GetNetMode() != NM_DedicatedServer)
		{
			// No shadows and a short reach: eight of these must stay cheap, and the partitions do not stop the light
			Light = NewObject<UPointLightComponent>(this, TEXT("Light"));
			Light->SetupAttachment(Root);
			Light->SetRelativeLocation(FVector(0.f, 0.f, -30.f));
			Light->SetIntensityUnits(ELightUnits::Lumens);
			Light->SetIntensity(LampLumens);
			Light->SetLightColor(FLinearColor(1.f, 0.78f, 0.5f));
			Light->SetAttenuationRadius(430.f);
			Light->SetSourceRadius(4.f);
			Light->SetCastShadows(false);
			Light->MaxDrawDistance = 3000.f;
			Light->MaxDistanceFadeRange = 600.f;
			Light->RegisterComponent();
		}
		break;
	}
	case EDormFixture::Decor:
		InteractBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetStaticMesh(DecorMesh);
		Mesh->SetCollisionProfileName(TEXT("BlockAll")); // lockers and crates
		Mesh->SetCullDistance(2800.f);
		break;
	}
}

void ADormFixture::OnRep_On()
{
	if (HasActorBegunPlay())
	{
		ApplyOn();
	}
}

void ADormFixture::ApplyOn()
{
	if (Type == EDormFixture::Lamp)
	{
		if (Light)
		{
			Light->SetVisibility(bOn);
		}
		if (BulbMaterial)
		{
			BulbMaterial->SetScalarParameterValue(TEXT("Glow"), bOn ? 1.f : 0.f);
		}
	}
	else if (Type == EDormFixture::Sink)
	{
		Mesh->SetVisibility(bOn);
		if (bOn && WaterLoop && !WaterAudio && GetNetMode() != NM_DedicatedServer)
		{
			WaterAudio = NewObject<UAudioComponent>(this, TEXT("WaterAudio"));
			WaterAudio->SetupAttachment(Root);
			WaterAudio->SetRelativeLocation(TapSpout);
			WaterAudio->bAutoActivate = false;
			WaterAudio->bAutoDestroy = false;
			WaterAudio->SetSound(WaterLoop);
			WaterAudio->AttenuationSettings = NearSound;
			WaterAudio->RegisterComponent();
		}
		if (WaterAudio)
		{
			if (bOn)
			{
				WaterAudio->FadeIn(0.15f);
			}
			else
			{
				WaterAudio->FadeOut(0.2f, 0.f);
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The seat

ADormFixture* ADormFixture::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<ADormFixture>(Seat->GetOwner()) : nullptr;
}

ADormFixture* ADormFixture::PaperLookedAtFromSeat(const ACH_Prisoner* Prisoner)
{
	const ADormFixture* Own = SatOn(Prisoner);
	if (!Own || Own->Type != EDormFixture::Toilet || !Prisoner->GetWorld())
	{
		return nullptr;
	}
	FVector Start = FVector::ZeroVector;
	FVector End = FVector::ZeroVector;
	Prisoner->GetInteractionTrace(Start, End);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(DormSeatUse), false, Prisoner);
	Params.AddIgnoredActor(Own);
	FHitResult Hit;
	if (Prisoner->GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		if (ADormFixture* Other = Cast<ADormFixture>(Hit.GetActor()); Other && Other->Type == EDormFixture::Paper)
		{
			return Other;
		}
	}
	return nullptr;
}

ADormFixture* ADormFixture::UsableFromSeat(const ACH_Prisoner* Prisoner)
{
	ADormFixture* Paper = PaperLookedAtFromSeat(Prisoner);
	return Paper ? Paper : SatOn(Prisoner);
}

void ADormFixture::UsePaperFromSeat(ACH_Prisoner* Prisoner)
{
	// Who: a prisoner on a toilet, by his own replicated seat. How far: only the roll nearest to that toilet, within SeatPaperRange;
	// the client names none. How often: the toilet's clock here, before the search, and the roll's own in Interact.
	ADormFixture* Own = SatOn(Prisoner);
	if (!Own || !Own->HasAuthority() || Own->Type != EDormFixture::Toilet)
	{
		return;
	}
	const double Now = Own->GetWorld()->GetTimeSeconds();
	if (Now < Own->NextUseTime)
	{
		return;
	}
	Own->NextUseTime = Now + Own->UseCooldown;

	ADormFixture* Paper = nullptr;
	double Nearest = FMath::Square(static_cast<double>(Own->SeatPaperRange));
	for (TActorIterator<ADormFixture> It(Own->GetWorld()); It; ++It)
	{
		const double Dist = FVector::DistSquared2D(It->GetActorLocation(), Own->GetActorLocation());
		if (It->Type == EDormFixture::Paper && Dist <= Nearest)
		{
			Nearest = Dist;
			Paper = *It;
		}
	}
	if (Paper)
	{
		IInteractableInterface::Execute_Interact(Paper, Prisoner->GetController());
	}
}

FVector ADormFixture::GetSeatEye() const
{
	return Type == EDormFixture::Bed ? BedEye : ToiletEye;
}

float ADormFixture::GetSeatViewPitch() const
{
	return Type == EDormFixture::Bed ? 22.f : -8.f;
}

void ADormFixture::SitDown(ACH_Prisoner* Prisoner)
{
	if (IsValid(Occupant) && Occupant != Prisoner && Occupant->GetSeat() == SeatPoint)
	{
		Tell(Prisoner, Type == EDormFixture::Bed ? TEXT("Bu yatak dolu.") : TEXT("Dolu! Sirani bekle."));
		return;
	}
	if (Prisoner->IsSeated())
	{
		Tell(Prisoner, TEXT("Once oturdugun yerden kalk."));
		return;
	}
	if (Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish())
	{
		Tell(Prisoner, TEXT("Once elindekini birak."));
		return;
	}
	if (const URYTactileComponent* Tactile = Prisoner->GetTactileComponent(); Tactile && Tactile->GetActiveStation())
	{
		return;
	}
	if (Prisoner->GetToolsComponent() && Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0); // nobody sleeps with an axe
	}
	Prisoner->SitInSeat(SeatPoint, Type == EDormFixture::Bed ? ERYSeatPose::Bed : ERYSeatPose::Toilet);
	if (Prisoner->GetSeat() != SeatPoint)
	{
		return;
	}
	Occupant = Prisoner;
	SetActorTickEnabled(true);
	if (Type == EDormFixture::Bed)
	{
		PlayFor(EDormSound::BedCreak);
		Tell(Prisoner, TEXT("Uzandin. Enerjin cabuk doluyor."));
	}
	else
	{
		ScheduleToiletNoise();
	}
	ForceNetUpdate();
}

void ADormFixture::StandUp(ACH_Prisoner* Prisoner)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(Prisoner) || Prisoner->GetSeat() != SeatPoint)
	{
		return;
	}
	Occupant = nullptr;
	SetActorTickEnabled(false);
	World->GetTimerManager().ClearTimer(NoiseTimer);
	ForceNetUpdate();
	Prisoner->LeaveSeat();
	if (Type == EDormFixture::Bed)
	{
		PlayFor(EDormSound::BedCreak);
	}
	else if (!Prisoner->IsTased())
	{
		Tell(Prisoner, TEXT("Rahatladin. Ellerini yikamayi unutma!"));
	}
	if (RYRagdoll::IsActive(Prisoner))
	{
		return; // its own recovery puts the body back on its feet
	}

	// Beside the bed (one long side is the wall, the other is open) or in front of the chair, where a standing body fits
	static const FVector2D BedSpots[] = { { 0.f, 92.f }, { 0.f, -92.f }, { 45.f, 92.f }, { 45.f, -92.f }, { -40.f, 92.f }, { -40.f, -92.f },
		{ 0.f, 120.f }, { 0.f, -120.f }, { 148.f, 0.f } };
	static const FVector2D ToiletSpots[] = { { 80.f, 0.f }, { 78.f, 30.f }, { 78.f, -30.f }, { 105.f, 0.f }, { 90.f, 60.f }, { 90.f, -60.f }, { 135.f, 0.f } };
	const TConstArrayView<FVector2D> Spots = Type == EDormFixture::Bed ? TConstArrayView<FVector2D>(BedSpots) : TConstArrayView<FVector2D>(ToiletSpots);

	const FTransform Seat = SeatPoint->GetComponentTransform();
	const UCapsuleComponent* Capsule = Prisoner->GetCapsuleComponent();
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule ? Capsule->GetScaledCapsuleRadius() : 34.f, HalfHeight);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(DormStandUp), false, Prisoner);
	for (const FVector2D& Spot : Spots)
	{
		const FVector At = Seat.TransformPosition(FVector(Spot.X, Spot.Y, HalfHeight));
		FHitResult Ground;
		if (!World->LineTraceSingleByChannel(Ground, At, At - FVector(0.f, 0.f, HalfHeight + 40.f), ECC_Pawn, Params) || Ground.bStartPenetrating
			|| Ground.ImpactNormal.Z < 0.7f)
		{
			continue;
		}
		const FVector Loc = Ground.ImpactPoint + FVector(0.f, 0.f, HalfHeight + 3.f);
		if (World->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params))
		{
			continue;
		}
		// Never through a wall: the way there is open above the rails
		FHitResult Wall;
		if (World->LineTraceSingleByObjectType(Wall, Seat.TransformPosition(FVector(0.f, 0.f, 112.f)), FVector(Loc.X, Loc.Y, Seat.GetLocation().Z + 112.f),
			FCollisionObjectQueryParams(ECC_WorldStatic), Params))
		{
			continue;
		}
		const FVector Out = Loc - Seat.GetLocation();
		const FRotator Face(0.f, Type == EDormFixture::Bed ? FMath::RadiansToDegrees(FMath::Atan2(Out.Y, Out.X)) : Seat.Rotator().Yaw, 0.f);
		if (Prisoner->TeleportTo(Loc, Face, false, true))
		{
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
			return;
		}
	}
	// Somebody stands in every spot: up onto the bed / chair itself
	const FVector Top = Seat.TransformPosition(FVector(0.f, 0.f, HalfHeight + (Type == EDormFixture::Bed ? 75.f : 100.f)));
	Prisoner->TeleportTo(Top, FRotator(0.f, Seat.Rotator().Yaw, 0.f), false, true);
	Prisoner->ForceNetUpdate();
}

void ADormFixture::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!HasAuthority() || !HasSeat())
	{
		SetActorTickEnabled(false);
		return;
	}
	if (IsValid(Occupant) && Occupant->GetSeat() == SeatPoint)
	{
		if (Occupant->IsTased())
		{
			StandUp(Occupant); // the shock throws him out
		}
		return;
	}
	// Gone without getting up: sent to the cell, left the game
	Occupant = nullptr;
	GetWorldTimerManager().ClearTimer(NoiseTimer);
	SetActorTickEnabled(false);
	ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------------------
// Using it (server)

void ADormFixture::Interact_Implementation(AController* Interactor)
{
	// Who: the server only, for the controller's own prisoner, on his feet or on this seat. How far: the server's own
	// trace found the fixture and the body must be near it. How often: one use per UseCooldown.
	const APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || Type == EDormFixture::Decor || Prisoner->IsTased() || Prisoner->IsGettingUp() || Prisoner->IsAdminSpectating()
		|| FVector::DistSquared(Prisoner->GetActorLocation(), InteractBox->GetComponentLocation()) > FMath::Square(UseRange))
	{
		return;
	}
	if (Prisoner->GetSeat() == SeatPoint)
	{
		StandUp(Prisoner); // never held up by somebody else's key presses
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextUseTime)
	{
		return;
	}
	NextUseTime = Now + UseCooldown;

	switch (Type)
	{
	case EDormFixture::Bed:
	case EDormFixture::Toilet:
		SitDown(Prisoner);
		break;
	case EDormFixture::Sink:
		PlayFor(EDormSound::TapSqueak);
		SetOn(!bOn);
		if (bOn)
		{
			Tell(Prisoner, TEXT("Elini yuzunu yikadin."));
		}
		break;
	case EDormFixture::Lamp:
		PlayFor(EDormSound::LampClick);
		SetOn(!bOn);
		break;
	case EDormFixture::Paper:
	{
		static const TCHAR* Lines[] = { TEXT("Biraz kagit kopardin."), TEXT("Rulo bitmek uzere, idareli kullan!"), TEXT("Zimpara gibi kagit..."),
			TEXT("Kagidin ustunde 'Kacis plani' yaziyor. Yok, alisveris listesiymis.") };
		PlayFor(EDormSound::Paper);
		Tell(Prisoner, Lines[FMath::RandHelper(UE_ARRAY_COUNT(Lines))]);
		break;
	}
	default:
		break;
	}
}

ERYHandGesture ADormFixture::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	switch (Type)
	{
	case EDormFixture::Sink:  return ERYHandGesture::Turn;
	case EDormFixture::Paper:
	case EDormFixture::Lamp:  return ERYHandGesture::Pull;
	default:                  return ERYHandGesture::None; // lies or sits down
	}
}

FText ADormFixture::GetInteractPrompt_Implementation() const
{
	switch (Type)
	{
	case EDormFixture::Bed:
	case EDormFixture::Toilet:
		if (IsValid(Occupant) && Occupant->GetSeat() == SeatPoint)
		{
			if (Occupant->IsLocallyControlled())
			{
				return FText::FromString(TEXT("[E] Kalk"));
			}
			return FText::FromString(Type == EDormFixture::Bed ? TEXT("Yatak Dolu") : TEXT("Tuvalet Dolu"));
		}
		return FText::FromString(Type == EDormFixture::Bed ? TEXT("[E] Yataga Uzan") : TEXT("[E] Tuvalete Otur"));
	case EDormFixture::Sink:
		return FText::FromString(bOn ? TEXT("[E] Muslugu Kapat") : TEXT("[E] Muslugu Ac"));
	case EDormFixture::Lamp:
		return FText::FromString(bOn ? TEXT("[E] Lambayi Sondur") : TEXT("[E] Lambayi Yak"));
	case EDormFixture::Paper:
		return FText::FromString(TEXT("[E] Kagit Kopar"));
	default:
		return FText::GetEmpty();
	}
}

void ADormFixture::SetOn(bool bNewOn)
{
	bOn = bNewOn;
	ApplyOn();
	ForceNetUpdate();
	if (Type == EDormFixture::Sink)
	{
		FTimerManager& Timers = GetWorldTimerManager();
		Timers.ClearTimer(OffTimer);
		if (bOn)
		{
			Timers.SetTimer(OffTimer, FTimerDelegate::CreateWeakLambda(this, [this]() { SetOn(false); }), FMath::Max(1.f, TapSeconds), false);
		}
	}
}

void ADormFixture::ScheduleToiletNoise()
{
	GetWorldTimerManager().SetTimer(NoiseTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
	{
		if (IsValid(Occupant) && Occupant->GetSeat() == SeatPoint)
		{
			PlayFor(FMath::RandBool() ? EDormSound::Fart : EDormSound::Plop);
			ScheduleToiletNoise();
		}
	}), FMath::Max(1.f, FMath::FRandRange(ToiletNoiseSeconds.X, ToiletNoiseSeconds.Y)), false);
}

// ---------------------------------------------------------------------------------------------------------------------
// Sounds and messages

void ADormFixture::PlayFor(EDormSound Sound)
{
	Multicast_Sound(Sound, static_cast<uint8>(FMath::RandHelper(255)));
}

void ADormFixture::Multicast_Sound_Implementation(EDormSound Sound, uint8 Variant)
{
	const TArray<TObjectPtr<USoundBase>>* Set = &Creaks;
	switch (Sound)
	{
	case EDormSound::Plop:      Set = &Plops; break;
	case EDormSound::Fart:      Set = &Farts; break;
	case EDormSound::TapSqueak: Set = &Squeaks; break;
	case EDormSound::Paper:     Set = &Papers; break;
	case EDormSound::LampClick: Set = &Clicks; break;
	default: break;
	}
	if (Set->Num() > 0 && GetNetMode() != NM_DedicatedServer)
	{
		const float Pitch = 0.94f + 0.12f * (Variant / 255.f);
		UGameplayStatics::PlaySoundAtLocation(this, (*Set)[Variant % Set->Num()], InteractBox->GetComponentLocation(), 1.f, Pitch, 0.f, NearSound);
	}
}

void ADormFixture::Tell(const ACH_Prisoner* Prisoner, const TCHAR* Text)
{
	if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Text));
	}
}
