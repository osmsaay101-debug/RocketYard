#include "Activities/DormFixture.h"
#include "Activities/OkeyTable.h"
#include "Activities/PistiTable.h"
#include "Core/DormLayout.h"
#include "Activities/DormCanteen.h"
#include "Activities/DormMirror.h"
#include "AI_And_Events/DormEscapePoster.h"
#include "AI_And_Events/DormMainDoor.h"

#include "Animation/RYRagdoll.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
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
	const FVector MirrorGlass(3.75f, 0.f, 152.f);

	// The lamp hangs from the steel beam this far above the cell's floor; the cord hangs beside it
	constexpr float LampTop = 343.f;
	const FVector CordTop(-30.f, 0.f, -3.f);
	constexpr float CordLength = 150.f;

	// G-57: the roll's axis in front of the wall, and its sizes as in M_Dorm_ToiletPaper / build_dorm_cell_props_g47.py paper()
	const FVector RollAxis(17.2f, 0.f, 71.7f);
	constexpr float FullRollRadius = 5.2f;
	constexpr float BareTubeRadius = 1.8f;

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
	DecorMeshB = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_CellDecorB.SM_Dorm_CellDecorB"));

	RollMesh = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_PaperRoll.SM_Dorm_PaperRoll"));
	SheetMesh = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_PaperSheet.SM_Dorm_PaperSheet"));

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
	AddSound(Tears, TEXT("/Game/Audio/Dorm/SFX_Dorm_PaperTear.SFX_Dorm_PaperTear"));
	AddSound(Clicks, TEXT("/Game/Audio/Dorm/SFX_Dorm_LampClick.SFX_Dorm_LampClick"));
}

void ADormFixture::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(ADormFixture, Type, COND_InitialOnly);
	DOREPLIFETIME(ADormFixture, bOn);
	DOREPLIFETIME(ADormFixture, Paper);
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
			F->Paper.TearsLeft = What == EDormFixture::Paper ? static_cast<uint8>(FMath::Clamp(F->TearsPerRoll, 1, 255)) : 0;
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
	// G-60: the front door that is locked at night, and the poster over the way out
	World->SpawnActor<ADormMainDoor>(ADormMainDoor::StaticClass(), House);
	World->SpawnActor<ADormEscapePoster>(ADormEscapePoster::StaticClass(), FTransform(House.GetRotation(),
		House.TransformPosition(ADormEscapePoster::HouseSpot + RYDormLayout::Place(TEXT("DormHole"), FTransform::Identity).GetLocation())));

	// G-08, G-109, G-128: the card table and the okey table in the yard, where the layout editor (G-129) has them, on the ground there and neither of them quite straight
	const auto SetUp = [World](UClass* Table, FName Row, const FTransform& Default)
	{
		FTransform At = RYDormLayout::Place(Row, Default);
		const FVector Spot = At.GetLocation();
		FHitResult Ground;
		if (World->LineTraceSingleByObjectType(Ground, Spot + FVector(0.0, 0.0, 100.0), Spot - FVector(0.0, 0.0, 100.0), FCollisionObjectQueryParams(ECC_WorldStatic)))
		{
			At.SetLocation(FVector(Spot.X, Spot.Y, Ground.ImpactPoint.Z));
		}
		World->SpawnActor<ASeatedGameTable>(Table, At);
	};
	SetUp(APistiTable::StaticClass(), TEXT("PistiTable"), FTransform(FRotator(0.f, 97.f, 0.f), FVector(11620.f, -15600.f, 446.6f)));
	SetUp(AOkeyTable::StaticClass(), TEXT("OkeyTable"), FTransform(FRotator(0.f, 81.f, 0.f), FVector(11990.f, -15600.f, 446.6f)));

	// G-70: the sheets that hide the hole in the wall round the island
	if (const FPiece* Gap = Pieces.FindByPredicate([](const FPiece& P) { return P.Mesh == FName(TEXT("SM_Dorm_Wall_Hole")); }))
	{
		World->SpawnActor<ADormWallSheet>(ADormWallSheet::StaticClass(), ADormWallSheet::SpotOnWall() * FTransform(Gap->At.GetRotation(), Gap->At.GetLocation()));
	}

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
	if (AGS_IslandState* GS = HasAuthority() && Type == EDormFixture::Paper ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		GS->OnPhaseChanged.AddUniqueDynamic(this, &ADormFixture::HandlePhaseChanged);
	}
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
		if (GetNetMode() != NM_DedicatedServer)
		{
			// G-64: the glass of SM_PrisonSinkMirror; its front lies 3.7 cm out of the wall. Every machine makes its own mirror
			FActorSpawnParameters Mine;
			Mine.Owner = this;
			Mine.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			GetWorld()->SpawnActor<ADormMirror>(ADormMirror::StaticClass(), FTransform(MirrorGlass) * GetActorTransform(), Mine);
		}
		break;
	case EDormFixture::Paper:
	{
		SetBox(FVector(16.f, 0.f, 62.f), FVector(13.f, 15.f, 24.f)); // the piece's origin is on the floor; the hanging paper counts too
		SetActorTickInterval(0.f); // it only ticks while something moves
		if (GetNetMode() == NM_DedicatedServer || !RollMesh || !SheetMesh)
		{
			break;
		}
		TornMesh = NewObject<UStaticMeshComponent>(this, TEXT("TornMesh"));
		TornMesh->SetupAttachment(Root);
		TornMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		TornMesh->SetCanEverAffectNavigation(false);
		TornMesh->SetVisibility(false);
		TornMesh->RegisterComponent();
		auto Dress = [](UStaticMeshComponent* Part, UStaticMesh* Shape)
		{
			Part->SetStaticMesh(Shape);
			Part->SetRelativeLocation(RollAxis);
			Part->SetCullDistance(2000.f);
			return Part->CreateDynamicMaterialInstance(0);
		};
		RollMaterial = Dress(Mesh, RollMesh);
		SheetMaterial = Dress(CordMesh, SheetMesh);
		TornMaterial = Dress(TornMesh, SheetMesh);
		if (TornMaterial)
		{
			TornMaterial->SetScalarParameterValue(TEXT("Wrap"), 0.f);
		}
		// Whoever joins now sees it as it is: thickness, hanging paper, and the rest of a turn
		SpinStart = GetWorld()->GetTimeSeconds() - (Paper.bOut ? FMath::Max(0.0, ServerNow() - Paper.OutSince) : 0.0);
		ShownFill = -1.f;
		SetActorTickEnabled(MovePaper(0.f));
		break;
	}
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
		// Cells 1-4 and cells 5-8: no two things are the same, so each side has its own pictures
		Mesh->SetStaticMesh(DecorMesh);
		CordMesh->SetStaticMesh(DecorMeshB);
		CordMesh->SetCastShadow(true);
		for (UStaticMeshComponent* Half : { Mesh.Get(), CordMesh.Get() })
		{
			Half->SetCollisionProfileName(TEXT("BlockAll")); // lockers and crates
			Half->SetCullDistance(2800.f);
		}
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
// G-57: the paper roll

double ADormFixture::ServerNow() const
{
	const AGameStateBase* GS = GetWorld()->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

void ADormFixture::UsePaper()
{
	if (!HasAuthority() || Type != EDormFixture::Paper || Paper.TearsLeft == 0)
	{
		return;
	}
	const FDormPaperRoll Old = Paper;
	Paper.bOut = !Paper.bOut;
	if (Paper.bOut)
	{
		Paper.OutSince = ServerNow();
	}
	else
	{
		--Paper.TearsLeft;
	}
	PlayPaper(Old);
	ForceNetUpdate();
}

void ADormFixture::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (NewPhase == EDayPhase::Day && HasAuthority() && Type == EDormFixture::Paper)
	{
		NewRoll();
	}
}

void ADormFixture::NewRoll()
{
	const FDormPaperRoll Old = Paper;
	Paper.TearsLeft = static_cast<uint8>(FMath::Clamp(TearsPerRoll, 1, 255));
	Paper.bOut = false;
	PlayPaper(Old);
	ForceNetUpdate();
}

void ADormFixture::OnRep_Paper(const FDormPaperRoll& Old)
{
	if (bTypeApplied) // before that ApplyType takes the state as it is
	{
		PlayPaper(Old);
	}
}

void ADormFixture::PlayPaper(const FDormPaperRoll& Old)
{
	if (!RollMaterial || !SheetMaterial || !TornMaterial)
	{
		return; // a dedicated server
	}
	if (Paper.TearsLeft < Old.TearsLeft)
	{
		TornAge = 0.f;
		TornMaterial->SetScalarParameterValue(TEXT("Length"), FMath::Max(ShownLength - SheetStub, 2.f));
		PlayHere(Tears);
	}
	if (RollAudio)
	{
		RollAudio->FadeOut(0.06f, 0.f);
		RollAudio = nullptr;
	}
	if (Paper.bOut)
	{
		const double Late = FMath::Max(0.0, ServerNow() - Paper.OutSince);
		SpinStart = GetWorld()->GetTimeSeconds() - (Late < 0.4 ? 0.0 : Late); // the way here is no lost paper
		if (Late < 0.4 && Papers.Num() > 0)
		{
			RollAudio = UGameplayStatics::SpawnSoundAttached(Papers[0], Mesh, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, true, 1.f, 1.f, 0.f, NearSound);
		}
	}
	SetActorTickEnabled(true);
}

bool ADormFixture::MovePaper(float DeltaSeconds)
{
	if (!RollMaterial || !SheetMaterial || !TornMaterial)
	{
		return false;
	}
	// Quick at first, then slower until it stands still
	const float Part = Paper.bOut ? FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - SpinStart) / FMath::Max(0.1f, SpinSeconds), 0.f, 1.f) : 0.f;
	const float Run = 1.f - FMath::Pow(1.f - Part, 1.7f);
	const float Length = Paper.TearsLeft > 0 ? FMath::Lerp(SheetStub, FMath::Max(SheetLength, SheetStub), Run) : 0.f;

	const float Fill = FMath::Clamp((Paper.TearsLeft - Run) / FMath::Max(1, TearsPerRoll), 0.f, 1.f);
	ShownFill = ShownFill < 0.f ? Fill : FMath::FInterpTo(ShownFill, Fill, DeltaSeconds, 12.f);
	if (FMath::IsNearlyEqual(ShownFill, Fill, 0.002f))
	{
		ShownFill = Fill;
	}
	// Every piece takes the same area off the roll's side: it gets thin faster and faster
	const float Radius = FMath::Sqrt(FMath::Lerp(FMath::Square(BareTubeRadius), FMath::Square(FullRollRadius), ShownFill));
	if (Length > ShownLength)
	{
		ShownTurn = FMath::Fmod(ShownTurn + (Length - ShownLength) / FMath::Max(Radius, 1.f), UE_TWO_PI);
	}
	ShownLength = Length;

	Mesh->SetRelativeRotation(FQuat(FVector::YAxisVector, ShownTurn)); // the front goes down
	RollMaterial->SetScalarParameterValue(TEXT("Radius"), Radius);
	CordMesh->SetVisibility(Length > 0.f);
	SheetMaterial->SetScalarParameterValue(TEXT("Radius"), Radius);
	SheetMaterial->SetScalarParameterValue(TEXT("Length"), Length);
	SheetMaterial->SetScalarParameterValue(TEXT("Swing"), Paper.bOut ? FMath::Min(1.f, 4.f * (1.f - Part)) * FMath::Min(1.f, 8.f * Part) : 0.f);

	if (TornAge >= 0.f)
	{
		TornAge += DeltaSeconds;
		const float Gone = TornAge / FMath::Max(0.05f, TornSeconds);
		TornMesh->SetVisibility(Gone < 1.f);
		TornMesh->SetRelativeLocation(RollAxis + FVector(10.f * Gone, 0.f, -SheetStub - 24.f * Gone * Gone));
		TornMaterial->SetScalarParameterValue(TEXT("Radius"), Radius);
		TornMaterial->SetScalarParameterValue(TEXT("Swing"), Gone);
		TornMaterial->SetScalarParameterValue(TEXT("Fade"), 1.f - FMath::Clamp((Gone - 0.2f) / 0.8f, 0.f, 1.f));
		if (Gone >= 1.f)
		{
			TornAge = -1.f;
		}
	}
	return (Paper.bOut && Part < 1.f) || ShownFill != Fill || TornAge >= 0.f;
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
	if (const APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()); PC && PC->IsLocalController() && PC->PlayerCameraManager && Prisoner->IsThirdPerson())
	{
		// G-249: he sees himself from outside: what the middle of the screen is on, as far as the wall behind him
		Start = PC->PlayerCameraManager->GetCameraLocation();
		End = Start + PC->PlayerCameraManager->GetCameraRotation().Vector() * 600.0;
	}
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
	ADormFixture* Roll = PaperLookedAtFromSeat(Prisoner);
	return Roll ? Roll : SatOn(Prisoner);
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

	ADormFixture* Roll = nullptr;
	double Nearest = FMath::Square(static_cast<double>(Own->SeatPaperRange));
	for (TActorIterator<ADormFixture> It(Own->GetWorld()); It; ++It)
	{
		const double Dist = FVector::DistSquared2D(It->GetActorLocation(), Own->GetActorLocation());
		if (It->Type == EDormFixture::Paper && Dist <= Nearest)
		{
			Nearest = Dist;
			Roll = *It;
		}
	}
	if (Roll)
	{
		IInteractableInterface::Execute_Interact(Roll, Prisoner->GetController());
	}
}

FVector ADormFixture::GetSeatEye() const
{
	return Type == EDormFixture::Bed ? BedEye : ToiletEye;
}

float ADormFixture::GetSeatViewPitch() const
{
	return Type == EDormFixture::Bed ? -30.f : -22.f;
}

float ADormFixture::GetSeatViewYaw() const
{
	return Type == EDormFixture::Bed ? 180.f : 155.f;
}

void ADormFixture::SitDown(ACH_Prisoner* Prisoner)
{
	if (IsValid(Occupant) && Occupant != Prisoner && Occupant->GetSeat() == SeatPoint)
	{
		Tell(Prisoner, Type == EDormFixture::Bed ? TEXT("Bu yatak dolu.") : TEXT("Dolu! Sıranı bekle."));
		return;
	}
	if (Prisoner->IsSeated())
	{
		Tell(Prisoner, TEXT("Önce oturduğun yerden kalk."));
		return;
	}
	if (Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish())
	{
		Tell(Prisoner, TEXT("Önce elindekini bırak."));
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
		Tell(Prisoner, TEXT("Uzandın. Enerjin çabuk doluyor."));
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
		Tell(Prisoner, TEXT("Rahatladın. Ellerini yıkamayı unutma!"));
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
	if (Type == EDormFixture::Paper)
	{
		SetActorTickEnabled(MovePaper(DeltaSeconds));
		return;
	}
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
			Tell(Prisoner, TEXT("Elini yüzünü yıkadın."));
		}
		break;
	case EDormFixture::Lamp:
		PlayFor(EDormSound::LampClick);
		SetOn(!bOn);
		break;
	case EDormFixture::Paper:
		if (Paper.TearsLeft == 0 && ADormCanteen::TakePaper(Prisoner)) // G-115
		{
			NewRoll();
			Tell(Prisoner, TEXT("Yeni rulo takıldı."));
		}
		else
		{
			UsePaper();
		}
		break;
	default:
		break;
	}
}

ERYHandGesture ADormFixture::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	switch (Type)
	{
	case EDormFixture::Sink:  return ERYHandGesture::Turn;
	case EDormFixture::Paper: return Paper.TearsLeft > 0 ? ERYHandGesture::Pull : ADormCanteen::HoldsPaper(Cast<ACH_Prisoner>(Who)) ? ERYHandGesture::Push : ERYHandGesture::None;
	case EDormFixture::Lamp:  return ERYHandGesture::Pull;
	default:                  return ERYHandGesture::None; // lies or sits down
	}
}

ERYUse ADormFixture::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Type == EDormFixture::Bed || Type == EDormFixture::Toilet ? ERYUse::Ride : ERYUse::Use;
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
				return RYUseKeys::Line(ERYUse::Ride, TEXT("Kalk"));
			}
			return FText::FromString(Type == EDormFixture::Bed ? TEXT("Yatak Dolu") : TEXT("Tuvalet Dolu"));
		}
		return RYUseKeys::Line(ERYUse::Ride, Type == EDormFixture::Bed ? TEXT("Yatağa Uzan") : TEXT("Tuvalete Otur"));
	case EDormFixture::Sink:
		return FText::FromString(bOn ? TEXT("[E] Musluğu Kapat") : TEXT("[E] Musluğu Aç"));
	case EDormFixture::Lamp:
		return FText::FromString(bOn ? TEXT("[E] Lambayı Söndür") : TEXT("[E] Lambayı Yak"));
	case EDormFixture::Paper:
		if (const APlayerController* PC = Paper.TearsLeft == 0 ? GetWorld()->GetFirstPlayerController() : nullptr; PC && ADormCanteen::HoldsPaper(Cast<ACH_Prisoner>(PC->GetPawn())))
		{
			return FText::FromString(TEXT("[E] Yeni Ruloyu Tak")); // G-115
		}
		return FText::FromString(Paper.TearsLeft == 0 ? TEXT("Kağıt Bitti") : Paper.bOut ? TEXT("[E] Kağıdı Kopar") : TEXT("[E] Ruloyu Çevir"));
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
	case EDormSound::LampClick: Set = &Clicks; break;
	default: break;
	}
	if (Set->Num() > 0 && GetNetMode() != NM_DedicatedServer)
	{
		const float Pitch = 0.94f + 0.12f * (Variant / 255.f);
		UGameplayStatics::PlaySoundAtLocation(this, (*Set)[Variant % Set->Num()], InteractBox->GetComponentLocation(), 1.f, Pitch, 0.f, NearSound);
	}
}

void ADormFixture::PlayHere(const TArray<TObjectPtr<USoundBase>>& Set)
{
	if (Set.Num() > 0)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Set[0], InteractBox->GetComponentLocation(), 1.f, FMath::FRandRange(0.94f, 1.06f), 0.f, NearSound);
	}
}

void ADormFixture::Tell(const ACH_Prisoner* Prisoner, const TCHAR* Text)
{
	if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Text));
	}
}
