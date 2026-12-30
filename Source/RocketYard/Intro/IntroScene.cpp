#include "Intro/IntroScene.h"

#include "Activities/SolitaryCell.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/IslandAtmosphereController.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"
#include "Intro/COMP_Intro.h"
#include "Intro/IntroPuppet.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileFX.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/WBP_Cinema.h"

using RYIntro::EShot;

namespace
{
	// ---- places on the map (cm)
	constexpr double SeaZ = 65.0;
	/** Where the ship lies: broadside, the gate of its port rail towards the sand */
	const FVector BerthAt(3420.0, -12100.0, SeaZ);
	constexpr float BerthYaw = 90.f;
	/** On the ship: the gate's sill, and the bow deck's free places. G-315: measured on Tools/Blender/build_ship_guard_g50.py (80 cm here are a metre there): the rail stands at Y 229 (X 500), 187 (X 640),
	 *  157 (X 700) on both sides, the water cannon at X 532 .. 612, Y -100 .. -20 with its barrel up to X 680, the bitts at X 644 .. 692, Y 130 .. 146, the windlass from X 738 on. A man takes 65 cm sideways */
	const FVector GateLocal(0.0, 254.0, 140.0);
	const FVector BowPlaces[] = { { 700, -12, 236 }, { 695, 62, 236 }, { 706, -90, 236 }, { 612, 28, 236 }, { 612, 106, 236 }, { 604, -136, 236 }, { 526, 64, 236 }, { 526, 142, 236 } };
	/** The plank from the gate to the sand */
	const FVector PlankFoot(2790.0, -12100.0, 104.0);
	/** The row on the beach, and the guard before it */
	const FVector RowMiddle(2420.0, -11960.0, 0.0);
	constexpr double RowGap = 92.0;
	const FVector SpeakerAt(2150.0, -11950.0, 0.0);
	/** The middle of the detector's arch; one walks through it along X */
	const FVector DetectorAt(3490.0, -14320.0, 400.0);
	constexpr double DetectorGap = 165.0, DetectorPace = 122.0;
	constexpr double CorridorX = 12690.0;

	constexpr double LineSeconds = 4.7;
	const TCHAR* const Speaker = TEXT("GARDİYAN");
	/** The user's words (G-309): why they are here, what they work, that they hand over all that is worth something */
	const TCHAR* const Speech[] = {
		TEXT("İnin bakalım! Buraya, yaptığınız şeylerin sonucunda geldiniz."),
		TEXT("Bundan sonra her gün çalışacaksınız: mısır, odun, balık, kaya toplayacaksınız."),
		TEXT("Her günün bir kotası var. Dolduracaksınız, bahane yok."),
		TEXT("Değerli ne bulursanız hepsini teslim edeceksiniz. Hepsini!"),
		TEXT("Saklamayı aklınızdan geçirmeyin, köprüde hepiniz X-ray'den geçiyorsunuz."),
		TEXT("Şimdi sıraya girin ve beni takip edin."),
	};
	constexpr int32 SpeechActs[] = { 0, 1, 0, 1, 3, 1 }; // UABP_Guard::Acts: 0 watch, 1 point, 3 inspect

	double IntroEase(double Share) { return FMath::SmoothStep(0.0, 1.0, Share); }
}

// ---------------------------------------------------------------------------------------------------------- the plan

RYIntro::FPlan::FPlan(int32 Passengers)
{
	const double More = FMath::Clamp(Passengers, 1, MaxPassengers) - 1;
	const double Lengths[] = { 6.5, 6.5, 7.0 + 1.1 * More, UE_ARRAY_COUNT(Speech) * LineSeconds + 0.8, 5.5 + DetectorGap / DetectorPace * More, 7.5, 8.5, 7.4 };
	static_assert(UE_ARRAY_COUNT(Lengths) == static_cast<int32>(EShot::Num));
	Starts[0] = 0.0;
	for (int32 i = 0; i < UE_ARRAY_COUNT(Lengths); ++i)
	{
		Starts[i + 1] = Starts[i] + Lengths[i];
	}
	Total = static_cast<float>(Starts[UE_ARRAY_COUNT(Lengths)]);
	ShutAt = Total - 1.3f;
}

EShot RYIntro::FPlan::ShotAt(double Seconds) const
{
	int32 i = 0;
	while (i + 1 < static_cast<int32>(EShot::Num) && Seconds >= Starts[i + 1])
	{
		++i;
	}
	return static_cast<EShot>(i);
}

FString RYIntro::LineAt(double Seconds, const FPlan& Plan)
{
	const EShot Shot = Plan.ShotAt(Seconds);
	const double In = Seconds - Plan.StartOf(Shot);
	if (Shot == EShot::Speech)
	{
		const int32 i = FMath::FloorToInt32((In - 0.4) / LineSeconds);
		return In >= 0.4 && i < UE_ARRAY_COUNT(Speech) && In - 0.4 - i * LineSeconds < LineSeconds - 0.25 ? FString(Speech[i]) : FString();
	}
	if (Shot == EShot::Detector && In > 0.6 && In < 4.6)
	{
		return TEXT("Tek tek! Sırayla dedektörden geçin.");
	}
	if (Shot == EShot::Cells && In > 0.6 && In < 5.0)
	{
		return TEXT("Herkes kendi hücresine. Marş!");
	}
	return FString();
}

// ---------------------------------------------------------------------------------------------------------- setting up

AIntroScene::AIntroScene()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	bReplicates = false;
	GetCameraComponent()->bConstrainAspectRatio = false;
}

FTransform AIntroScene::Berth()
{
	return FTransform(FRotator(0.f, BerthYaw, 0.f), BerthAt);
}

AIntroScene* AIntroScene::Start(UCOMP_Intro* Of)
{
	UWorld* World = Of ? Of->GetWorld() : nullptr;
	if (!World || !World->IsGameWorld() || !URYTactileFX::ShowsCosmetics(Of))
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	AIntroScene* Scene = World->SpawnActor<AIntroScene>(StaticClass(), FTransform(FVector(3300.0, -10900.0, 200.0)), Params);
	if (Scene)
	{
		Scene->Intro = Of;
		Scene->Clock = Of->GetSeconds();
	}
	return Scene;
}

bool AIntroScene::Runs(const UWorld* World)
{
	for (TActorIterator<AIntroScene> It(World); It; ++It)
	{
		return !It->IsActorBeingDestroyed();
	}
	return false;
}

UStaticMeshComponent* AIntroScene::AddMesh(const TCHAR* Path, USceneComponent* Parent)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	if (Parent)
	{
		C->SetupAttachment(Parent);
	}
	else
	{
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->SetUsingAbsoluteScale(true);
		C->SetupAttachment(GetRootComponent());
	}
	C->RegisterComponent();
	return C;
}

void AIntroScene::SetUp()
{
	bSetUp = true;
	const TArray<FRYIntroPassenger>& Passengers = Intro->GetPassengers();
	NumPassengers = FMath::Min(Passengers.Num(), RYIntro::MaxPassengers);

	const auto Root = [this]()
	{
		USceneComponent* C = NewObject<USceneComponent>(this);
		C->SetMobility(EComponentMobility::Movable);
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->SetupAttachment(GetRootComponent());
		C->RegisterComponent();
		return C;
	};
	ShipRoot = Root();
	AddMesh(TEXT("/Game/Art/Ships/GuardShip/SM_Boat_GuardShip.SM_Boat_GuardShip"), ShipRoot);

	// The plank: a board with cross bars, from the sill of the gate down to the sand
	PlankRoot = Root();
	const FVector Top = Berth().TransformPosition(GateLocal) + FVector(20.0, 0.0, 0.0);
	const double Long = FVector::Dist(Top, PlankFoot);
	PlankRoot->SetWorldLocationAndRotation((Top + PlankFoot) * 0.5, (PlankFoot - Top).Rotation());
	UMaterialInterface* Wood = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/DormIsland/M_Gangplank_Wood.M_Gangplank_Wood"));
	for (int32 i = 0; i <= 11; ++i)
	{
		UStaticMeshComponent* Board = AddMesh(TEXT("/Engine/BasicShapes/Cube.Cube"), PlankRoot);
		Board->SetMaterial(0, Wood);
		if (i < 3) // three boards side by side, none quite like the other
		{
			Board->SetRelativeLocation(FVector((i % 2) * 7.0 - 3.0, (i - 1) * 31.0, -4.0));
			Board->SetRelativeScale3D(FVector(Long / 100.0, 0.295, 0.05));
		}
		else
		{
			Board->SetRelativeLocation(FVector((i - 7.0) * Long / 9.4, 0.0, 0.2));
			Board->SetRelativeScale3D(FVector(0.055, 0.86, 0.035));
		}
	}

	UMaterialInterface* FoamLook = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Ships/Shared/M_BoatFoam.M_BoatFoam"));
	for (int32 i = 0; i < 26; ++i)
	{
		UStaticMeshComponent* Patch = AddMesh(TEXT("/Engine/BasicShapes/Plane.Plane"), nullptr);
		Patch->SetCastShadow(false);
		UMaterialInstanceDynamic* Own = UMaterialInstanceDynamic::Create(FoamLook, this);
		Patch->SetMaterial(0, Own);
		Patch->SetVisibility(false);
		Foam.Add(Patch);
		FoamLooks.Add(Own);
	}

	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	for (int32 i = 0; i < NumPassengers + 2; ++i)
	{
		AIntroPuppet* Puppet = GetWorld()->SpawnActor<AIntroPuppet>(AIntroPuppet::StaticClass(), Berth(), Params);
		if (i < NumPassengers)
		{
			Puppet->DressAsPrisoner(Passengers[i].Look);
			Puppet->PutInCuffs(); // G-315: from the ship to his cell
		}
		else
		{
			Puppet->DressAsGuard(i - NumPassengers);
		}
		Puppets.Add(Puppet);
	}
	Walks.SetNum(Puppets.Num());
	Yaws.Init(0.f, Puppets.Num());
	Heights.Init(0.f, Puppets.Num());
	bBeeped.Init(false, Puppets.Num());

	for (TActorIterator<AIslandAtmosphereController> It(GetWorld()); It; ++It)
	{
		Sky = *It;
		Sky->SetSceneSky(EIslandAtmospherePreset::Evening_Sunset);
		break;
	}
}

void AIntroScene::HideTheOthers(APlayerController* PC)
{
	// The players' own bodies wait in the dorm, and the guards of the day stand where the figures walk: only this picture is without them
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		if (It->IsA<ACH_Prisoner>() || It->IsA<AAI_GuardPatrol>())
		{
			PC->HiddenActors.AddUnique(*It);
			TArray<AActor*> WithHim;
			It->GetAttachedActors(WithHim);
			for (AActor* Thing : WithHim)
			{
				PC->HiddenActors.AddUnique(Thing);
			}
		}
	}
}

void AIntroScene::PutBack()
{
	if (Sky.IsValid())
	{
		Sky->SetSceneSky(EIslandAtmospherePreset::AutoRuntime);
	}
	if (Screen)
	{
		Screen->RemoveFromParent();
		Screen = nullptr;
	}
	for (AIntroPuppet* Puppet : Puppets)
	{
		if (IsValid(Puppet))
		{
			Puppet->Destroy();
		}
	}
	Puppets.Reset();
	APlayerController* PC = Holder.Get();
	Holder.Reset();
	if (!PC)
	{
		return;
	}
	PC->HiddenActors.RemoveAll([](const TObjectPtr<AActor>& Who) { return !IsValid(Who) || Who->IsA<APawn>() || Cast<APawn>(Who->GetAttachParentActor()); });
	PC->SetIgnoreMoveInput(false);
	PC->SetIgnoreLookInput(false);
	if (APawn* Pawn = StilledPawn.Get())
	{
		Pawn->EnableInput(PC);
	}
	UWBP_Cinema::ShowGameScreen(PC, true);
	if (PC->GetViewTarget() == this && PC->GetPawn())
	{
		PC->SetViewTarget(PC->GetPawn());
	}
	if (PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager->StartCameraFade(1.f, 0.f, 1.6f, FLinearColor::Black, false, false); // he opens his eyes in his cell
	}
}

void AIntroScene::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	PutBack();
	Super::EndPlay(EndPlayReason);
}

// ---------------------------------------------------------------------------------------------------------- every frame

void AIntroScene::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const UCOMP_Intro* Of = Intro.Get();
	if (!Of || !Of->IsPlaying() || !PC || !PC->PlayerCameraManager)
	{
		Destroy();
		return;
	}
	if (!bSetUp)
	{
		Screen = UWBP_Cinema::Show(PC); // black from the first moment on
		SetUp();
		Holder = PC;
		if (APC_PrisonerController_K2* K2 = Cast<APC_PrisonerController_K2>(PC))
		{
			K2->CloseAllWindows();
		}
		UWBP_Cinema::ShowGameScreen(PC, false);
		PC->SetIgnoreMoveInput(true);
		PC->SetIgnoreLookInput(true);
		StilledPawn = PC->GetPawn();
		if (StilledPawn.IsValid())
		{
			StilledPawn->DisableInput(PC);
		}
	}

	const double Real = Of->GetSeconds();
	Clock += DeltaSeconds;
	Clock = FMath::Abs(Real - Clock) > 0.6 ? Real : FMath::Lerp(Clock, Real, FMath::Min(1.0, DeltaSeconds * 1.5));

	const RYIntro::FPlan Plan(NumPassengers);
	const EShot Shot = Plan.ShotAt(Clock);
	const double In = Clock - Plan.StartOf(Shot);
	const bool bJump = Shot != Shown;
	if (bJump)
	{
		Shown = Shot;
		BeginShot(Shot);
	}
	HideTheOthers(PC);
	MoveShip(Shot, In, DeltaSeconds);
	MovePuppets(In, DeltaSeconds, bJump);
	MoveCamera(Shot, In, Plan.LengthOf(Shot));
	if (PC->GetViewTarget() != this)
	{
		PC->SetViewTarget(this);
	}

	if (Screen)
	{
		// Dark at the beginning, at the end, and for a moment where the place changes
		double Black = 1.0 - FMath::Clamp((Clock - 0.8) / 1.6, 0.0, 1.0);
		Black = FMath::Max(Black, FMath::Clamp((Clock - (Plan.Total - 0.75)) / 0.45, 0.0, 1.0));
		for (const EShot Cut : { EShot::Landing, EShot::Detector, EShot::Bridge, EShot::Yard, EShot::Cells })
		{
			Black = FMath::Max(Black, 1.0 - FMath::Abs(Clock - Plan.StartOf(Cut)) / 0.32);
		}
		Screen->SetBlack(static_cast<float>(Black));
		Screen->SetLine(Speaker, RYIntro::LineAt(Clock, Plan));
		const int32 Here = Of->CountHere();
		const FString Votes = Here > 1 ? FString::Printf(TEXT(" (%d/%d)"), Of->GetVotes(), Here) : FString();
		Screen->SetHint((bVoted ? TEXT("Diğerleri bekleniyor") : TEXT("[BOŞLUK] Geç")) + Votes);
	}
	if (!bVoted && Clock > 1.0 && (PC->WasInputKeyJustPressed(EKeys::SpaceBar) || PC->WasInputKeyJustPressed(EKeys::Escape)))
	{
		if (APC_PrisonerController_K2* K2 = Cast<APC_PrisonerController_K2>(PC))
		{
			bVoted = true;
			K2->Server_SkipIntro();
		}
	}
}

FVector AIntroScene::Aboard(const FVector& Local) const
{
	return ShipRoot->GetComponentTransform().TransformPosition(Local);
}

double AIntroScene::GroundUnder(const FVector& At, double Near, double StepUp) const
{
	FHitResult Hit;
	FCollisionObjectQueryParams Still(ECC_WorldStatic);
	const FVector From(At.X, At.Y, Near + StepUp);
	// As wide as a foot is long: a thin line falls through between the boards of the bridge
	return GetWorld()->SweepSingleByObjectType(Hit, From, From - FVector(0.0, 0.0, 700.0), FQuat::Identity, Still, FCollisionShape::MakeBox(FVector(16.0, 16.0, 1.0)), FCollisionQueryParams(SCENE_QUERY_STAT(IntroGround), true)) ? Hit.ImpactPoint.Z : Near;
}

void AIntroScene::BeginShot(EShot Shot)
{
	const TArray<FRYIntroPassenger>& Passengers = Intro->GetPassengers();
	const int32 Speaks = NumPassengers, Helps = NumPassengers + 1; // the two guards
	for (int32 i = 0; i < Walks.Num(); ++i)
	{
		Walks[i] = FWalk();
		Heights[i] = 400.f; // the bridge and everything behind it
		bBeeped[i] = false;
	}
	const auto InRow = [this](int32 i) { return RowMiddle + FVector((i % 2) * 14.0, ((NumPassengers - 1) * 0.5 - i) * RowGap, 0.0); };

	switch (Shot)
	{
	case EShot::Sea:
	case EShot::Deck:
		for (int32 i = 0; i < NumPassengers; ++i)
		{
			Walks[i].Points = { BowPlaces[i] };
			Walks[i].bAboard = true;
			Walks[i].EndYaw = static_cast<float>((i * 37) % 23 - 11);
		}
		Walks[Speaks].Points = { SpeakerAt };
		Walks[Helps].Points = { FVector(442.0, -16.0, 236.0) }; // he stands behind them
		Walks[Helps].bAboard = true;
		Walks[Helps].Act = 0;
		Heights[Speaks] = 230.f;
		break;

	case EShot::Landing:
	{
		const FVector Sill = Berth().TransformPosition(GateLocal), Top = Sill + FVector(20.0, 0.0, 0.0);
		for (int32 i = 0; i < NumPassengers; ++i)
		{
			const FVector From = Berth().TransformPosition(i < 4 ? FVector(-5.0, 185.0 - i * 78.0, 140.0) : FVector(-95.0, 150.0 - (i - 4) * 78.0, 140.0));
			Walks[i].Points = { From, i < 4 ? Top : Berth().TransformPosition(FVector(-5.0, 150.0, 140.0)), Top, PlankFoot, InRow(i) };
			Walks[i].Delay = 0.5 + 1.1 * i;
			Walks[i].EndYaw = 180.f;
			Heights[i] = 100.f;
		}
		Walks[Speaks].Points = { SpeakerAt };
		Walks[Speaks].Act = 0;
		Heights[Speaks] = 230.f;
		Walks[Helps].Points = { Berth().TransformPosition(FVector(95.0, 170.0, 140.0)) }; // beside the gate
		Walks[Helps].EndYaw = 200.f;
		Walks[Helps].Act = 1;
		break;
	}

	case EShot::Speech:
		for (int32 i = 0; i < NumPassengers; ++i)
		{
			Walks[i].Points = { InRow(i) };
			Walks[i].EndYaw = 180.f + static_cast<float>(((NumPassengers - 1) * 0.5 - i) * -5.0); // they all look at him
			Heights[i] = 190.f;
		}
		Walks[Speaks].Points = { SpeakerAt };
		Walks[Helps].Points = { FVector(2560.0, RowMiddle.Y - (NumPassengers * 0.5 + 0.8) * RowGap, 0.0) };
		Walks[Helps].EndYaw = 165.f;
		Walks[Helps].Act = 0;
		Heights[Speaks] = 230.f;
		Heights[Helps] = 160.f;
		break;

	case EShot::Detector:
		for (int32 i = 0; i < NumPassengers; ++i)
		{
			Walks[i].Points = { FVector(3190.0 - i * DetectorGap, DetectorAt.Y, 0.0), FVector(4500.0, DetectorAt.Y, 0.0) };
			Walks[i].Speed = DetectorPace;
		}
		Walks[Speaks].Points = { FVector(3740.0, -14185.0, 0.0) };
		Walks[Speaks].EndYaw = 215.f;
		Walks[Speaks].Act = 0;
		Walks[Helps].Points = { FVector(2560.0, -14185.0, 0.0) };
		Walks[Helps].EndYaw = -60.f;
		Walks[Helps].Act = 1;
		break;

	case EShot::Bridge:
	case EShot::Yard:
	{
		// The speaker goes first, the other one last, two abreast between them
		const bool bBridge = Shot == EShot::Bridge;
		const FVector From = bBridge ? FVector(6050.0, -14400.0, 0.0) : FVector(10267.0, -14582.0, 0.0);
		const FVector To = bBridge ? FVector(8600.0, -14400.0, 0.0) : FVector(12351.0, -15964.0, 0.0); // G-314: past the bench of the yard, on the open side
		const FVector Way = (To - From).GetSafeNormal2D(), Side(-Way.Y, Way.X, 0.0);
		for (int32 i = 0; i < Walks.Num(); ++i)
		{
			const double Back = i == Speaks ? -210.0 : i == Helps ? ((NumPassengers + 1) / 2) * 130.0 + 90.0 : (i / 2) * 130.0;
			const double Out = i == Speaks && bBridge ? -105.0 : i >= NumPassengers ? 0.0 : NumPassengers == 1 ? 0.0 : (i % 2 ? 48.0 : -48.0);
			Walks[i].Points = { From - Way * Back + Side * Out, To - Way * Back + Side * Out };
			Walks[i].Speed = 150.0;
		}
		break;
	}

	case EShot::Cells:
		for (int32 i = 0; i < NumPassengers; ++i)
		{
			const int32 Number = FMath::Clamp<int32>(Passengers[i].Cell, 1, ASolitaryCell::NumCells);
			const FTransform Door = ASolitaryCell::GetDoorPlace(Number);
			const FVector Middle = Door.TransformPosition(FVector(0.0, -68.0, 0.0));
			const FVector Inside = Door.TransformPosition(FVector(-150.0, -68.0, 0.0));
			const double Lane = CorridorX + (Number <= 4 ? 42.0 : -42.0);
			Walks[i].Points = { FVector(Lane, FMath::Min(Middle.Y + 430.0, -16370.0), 0.0), FVector(Lane, Middle.Y + 40.0, 0.0), FVector(Middle.X, Middle.Y, 0.0), FVector(Inside.X, Inside.Y, 0.0) };
			Walks[i].Delay = 0.15 * i;
			Walks[i].Speed = 145.0;
			Walks[i].EndYaw = static_cast<float>(Door.Rotator().Yaw);
			Heights[i] = 446.f;
		}
		Walks[Speaks].Points = { FVector(CorridorX, -18230.0, 0.0) };
		Walks[Speaks].EndYaw = 90.f;
		Walks[Speaks].Act = 1;
		Walks[Helps].Points = { FVector(CorridorX - 90.0, -16280.0, 0.0) };
		Walks[Helps].EndYaw = -90.f;
		Heights[Speaks] = Heights[Helps] = 446.f;
		break;

	default:
		break;
	}
	const bool bShip = Shot <= EShot::Speech;
	ShipRoot->SetVisibility(bShip, true);
	PlankRoot->SetVisibility(Shot == EShot::Landing || Shot == EShot::Speech, true);
}

void AIntroScene::MoveShip(EShot Shot, double Seconds, float DeltaSeconds)
{
	if (Shot > EShot::Speech)
	{
		return;
	}
	const double Bob = FMath::Sin(Clock * 1.15) * 5.0;
	if (Shot >= EShot::Landing)
	{
		for (UStaticMeshComponent* Patch : Foam)
		{
			Patch->SetVisibility(false);
		}
		ShipRoot->SetWorldLocationAndRotation(BerthAt + FVector(0.0, 0.0, Bob * 0.3), FRotator(0.4f * FMath::Sin(Clock * 0.7), BerthYaw, 0.5f * FMath::Sin(Clock * 0.9)));
		return;
	}

	// She comes in from the sea with the sun before her bow, slower and slower
	const auto PlaceAt = [](double T) { return FVector(6050.0 - 1950.0 * (1.0 - FMath::Square(1.0 - FMath::Clamp(T / 14.5, 0.0, 1.0))), -11500.0, SeaZ); };
	const FVector Now = PlaceAt(Clock);
	ShipRoot->SetWorldLocationAndRotation(Now + FVector(0.0, 0.0, Bob), FRotator(0.9f * FMath::Sin(Clock * 1.0), 180.f, 1.4f * FMath::Sin(Clock * 0.8)));

	// The wake: every patch follows from the moment it was left behind
	constexpr double Every = 0.42, Life = 3.4;
	const int32 Newest = FMath::FloorToInt32(Clock / Every);
	for (int32 i = 0; i < Foam.Num(); ++i)
	{
		const int32 Born = Newest - i / 3;
		const double Age = Clock - Born * Every;
		const bool bLives = Age < Life && Born >= -8;
		Foam[i]->SetVisibility(bLives);
		if (!bLives)
		{
			continue;
		}
		FRandomStream Dice(Born * 97 + i % 3);
		const FVector Then = PlaceAt(Born * Every);
		const int32 Kind = i % 3; // the stern, the two sides of the bow
		const FVector At = Then + (Kind == 0 ? FVector(930.0, Dice.FRandRange(-60.f, 60.f), 0.0) : FVector(-560.0 + Age * 60.0, (Kind == 1 ? 1.0 : -1.0) * (190.0 + Age * 75.0), 0.0));
		const double Old = Age / Life;
		const double Size = FMath::Lerp(Kind == 0 ? 330.0 : 170.0, Kind == 0 ? 900.0 : 480.0, FMath::Sqrt(Old));
		Foam[i]->SetWorldLocationAndRotation(FVector(At.X, At.Y, SeaZ + 4.0 + i * 0.15), FRotator(0.f, Dice.FRand() * 360.f, 0.f));
		Foam[i]->SetWorldScale3D(FVector(Size / 100.0, Size / 100.0, 1.0));
		FoamLooks[i]->SetScalarParameterValue(TEXT("Opacity"), static_cast<float>((Kind == 0 ? 0.75 : 0.6) * FMath::Pow(1.0 - Old, 1.5)));
	}
	if (Shot == EShot::Sea && Clock >= NextSplash)
	{
		NextSplash = Clock + 0.3;
		for (const double Side : { -1.0, 1.0 })
		{
			URYTactileFX::Burst(this, Now + FVector(-770.0, Side * 95.0, 12.0), FVector(-0.3, Side * 0.8, 0.9), FRYBurstParams::Splash(5));
		}
	}
}

void AIntroScene::MovePuppets(double Seconds, float DeltaSeconds, bool bJump)
{
	for (int32 i = 0; i < Puppets.Num(); ++i)
	{
		const FWalk& Walk = Walks[i];
		AIntroPuppet* Puppet = Puppets[i];
		if (!IsValid(Puppet) || Walk.Points.Num() == 0)
		{
			continue;
		}
		double Gone = FMath::Max(0.0, Seconds - Walk.Delay) * Walk.Speed;
		FVector At = Walk.Points[0], Way = FVector::ZeroVector;
		bool bOwnHeight = At.Z != 0.0;
		for (int32 p = 0; p + 1 < Walk.Points.Num(); ++p)
		{
			const FVector From = Walk.Points[p], To = Walk.Points[p + 1];
			const double Long = FVector::Dist2D(From, To);
			if (Long < 1.0)
			{
				continue;
			}
			const double Share = FMath::Min(1.0, Gone / Long);
			At = FMath::Lerp(From, To, Share);
			bOwnHeight = From.Z != 0.0 && To.Z != 0.0;
			if (Gone < Long)
			{
				Way = (To - From).GetSafeNormal2D();
				break;
			}
			Gone -= Long;
		}
		const bool bWalks = !Way.IsNearlyZero() && Seconds > Walk.Delay;

		// Where he looks, and he turns round like a man
		float Yaw = Way.IsNearlyZero() ? Walk.EndYaw : static_cast<float>(Way.Rotation().Yaw);
		Yaws[i] = bJump ? Yaw : FMath::FixedTurn(Yaws[i], Yaw, 260.f * DeltaSeconds);

		if (Walk.bAboard)
		{
			Puppet->Put(Aboard(At), static_cast<float>(ShipRoot->GetComponentRotation().Yaw) + Yaws[i], FVector::ZeroVector);
		}
		else
		{
			const double Height = bOwnHeight ? At.Z : GroundUnder(At, Heights[i], bJump ? 90.0 : 40.0); // G-314: a stair, but no bench and no machine
			Heights[i] = static_cast<float>(bJump || bOwnHeight ? Height : FMath::FInterpTo(static_cast<double>(Heights[i]), Height, DeltaSeconds, 14.0));
			Puppet->Put(FVector(At.X, At.Y, Heights[i]), Yaws[i], bWalks ? Way * Walk.Speed : FVector::ZeroVector);
		}
		Puppet->Act = Walk.Act;

		if (Shown == EShot::Detector && i < NumPassengers && !bBeeped[i] && At.X >= DetectorAt.X)
		{
			bBeeped[i] = true;
			URYTactileFX::Sound(this, URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SFX_Detector_Beep.SFX_Detector_Beep")), ERYProcSfx::Click, DetectorAt + FVector(0.0, 0.0, 150.0), 0.8f);
			URYTactileFX::Flash(this, DetectorAt + FVector(0.0, 0.0, 190.0), FLinearColor(0.35f, 1.f, 0.45f), 900.f, 420.f, 0.45f);
		}
	}
	if (Shown == EShot::Speech && Puppets.IsValidIndex(NumPassengers))
	{
		const int32 Line = FMath::Clamp(FMath::FloorToInt32((Seconds - 0.4) / LineSeconds), 0, UE_ARRAY_COUNT(SpeechActs) - 1);
		const bool bGestures = SpeechActs[Line] == 0 || Seconds - 0.4 - Line * LineSeconds < 2.8;
		Puppets[NumPassengers]->Act = bGestures ? SpeechActs[Line] : 0;
		Puppets[NumPassengers]->Mood = Line == 3 ? ERYAvatarMood::Angry : ERYAvatarMood::Calm;
	}
}

void AIntroScene::MoveCamera(EShot Shot, double Seconds, double Length)
{
	FVector Eye, Target;
	float Fov = 60.f;
	const double Share = FMath::Clamp(Seconds / Length, 0.0, 1.0);
	switch (Shot)
	{
	case EShot::Sea: // low over the water, she grows
		Eye = FMath::Lerp(FVector(3350.0, -10850.0, 135.0), FVector(3480.0, -10950.0, 175.0), Share);
		Target = ShipRoot->GetComponentLocation() + FVector(-250.0, 0.0, 280.0);
		Fov = FMath::Lerp(46.f, 52.f, static_cast<float>(Share));
		break;

	case EShot::Deck: // over their shoulders, the island before them
		Eye = Aboard(FMath::Lerp(FVector(330.0, 70.0, 500.0), FVector(395.0, 25.0, 465.0), IntroEase(Share)));
		Target = Aboard(FVector(1500.0, 10.0, 330.0));
		Fov = 68.f;
		break;

	case EShot::Landing:
		Eye = FMath::Lerp(FVector(2330.0, -12780.0, 330.0), FVector(2240.0, -12480.0, 350.0), IntroEase(Share));
		Target = FMath::Lerp(FVector(3080.0, -12080.0, 250.0), FVector(2640.0, -11960.0, 230.0), IntroEase(Share));
		Fov = 62.f;
		break;

	case EShot::Speech:
	{
		const double Half = NumPassengers * 0.5 * RowGap;
		const FVector Face = SpeakerAt + FVector(0.0, 0.0, 395.0);
		const FVector Row = RowMiddle + FVector(0.0, 0.0, 320.0);
		const int32 Line = FMath::Clamp(FMath::FloorToInt32((Seconds - 0.2) / LineSeconds), 0, UE_ARRAY_COUNT(Speech) - 1);
		const double Of = FMath::Clamp((Seconds - 0.2 - Line * LineSeconds) / LineSeconds, 0.0, 1.0);
		switch (Line)
		{
		case 0: // past their shoulders at him
			Eye = FVector(2590.0, RowMiddle.Y - 175.0 + 40.0 * Of, 385.0);
			Target = Face - FVector(0.0, 0.0, 25.0);
			Fov = 50.f;
			break;
		case 1: // past him at the row, the ship behind them
			Eye = FVector(1930.0, SpeakerAt.Y + 170.0 - 50.0 * Of, 455.0);
			Target = Row - FVector(0.0, 0.0, 20.0);
			Fov = 60.f;
			break;
		case 2:
			Eye = Face + FVector(205.0 - 30.0 * Of, -70.0, -12.0);
			Target = Face - FVector(0.0, 0.0, 10.0);
			Fov = 42.f;
			break;
		case 3: // along their faces
			Eye = Row + FVector(-205.0, FMath::Lerp(-Half, Half, IntroEase(Of)) - 60.0, 22.0);
			Target = Row + FVector(0.0, FMath::Lerp(-Half, Half, IntroEase(Of)) * 0.9, 8.0);
			Fov = 52.f;
			break;
		case 4:
			Eye = Face + FVector(260.0, 130.0, -75.0);
			Target = Face - FVector(0.0, 15.0 * Of, 12.0);
			Fov = 44.f;
			break;
		default: // all of them
			Eye = FVector(1980.0, SpeakerAt.Y - 620.0, 470.0 + 40.0 * Of);
			Target = FVector(2380.0, RowMiddle.Y, 270.0);
			Fov = 64.f;
			break;
		}
		break;
	}

	case EShot::Detector:
		Eye = FMath::Lerp(FVector(3995.0, -14402.0, 600.0), FVector(3940.0, -14402.0, 600.0), Share);
		Target = FVector(3400.0, -14270.0, 500.0);
		Fov = 62.f;
		break;

	case EShot::Bridge: // before them, going backwards
	{
		const double X = 6050.0 + 150.0 * Seconds;
		Eye = FVector(X + 760.0, -14290.0, 610.0);
		Target = FVector(X - 40.0, -14410.0, 520.0);
		Fov = 58.f;
		break;
	}

	case EShot::Yard: // up over the wall of trees: the whole yard
		Eye = FMath::Lerp(FVector(9650.0, -14480.0, 640.0), FVector(9750.0, -14050.0, 1330.0), IntroEase(Share));
		Target = FMath::Lerp(FVector(11500.0, -15600.0, 520.0), FVector(12300.0, -15900.0, 430.0), IntroEase(Share));
		Fov = 72.f;
		break;

	default: // down the corridor
		Eye = FMath::Lerp(FVector(CorridorX, -16210.0, 655.0), FVector(CorridorX, -16560.0, 640.0), IntroEase(Share));
		Target = FVector(CorridorX, -17900.0, 525.0);
		Fov = 74.f;
		break;
	}
	// A hand holds it
	const FVector Sway(FMath::Sin(Clock * 0.9), FMath::Sin(Clock * 1.3 + 1.0), FMath::Sin(Clock * 1.1 + 2.0));
	SetActorLocationAndRotation(Eye + Sway * 2.0, (Target + Sway * 1.5 - Eye).Rotation());
	GetCameraComponent()->SetFieldOfView(Fov);
}
