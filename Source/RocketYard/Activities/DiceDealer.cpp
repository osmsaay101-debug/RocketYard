#include "Activities/DiceDealer.h"
#include "GameFramework/GameStateBase.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Net/UnrealNetwork.h"
#include "Tactile/RYTactileFX.h"

ADiceDealer::ADiceDealer()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	DealerMesh = FDockNpc::Create(this, RootComponent, FVector::ZeroVector);
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(50.f, 0.f, 92.f), FVector(90.f, 50.f, 92.f));

	TableMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TableMesh"));
	TableMesh->SetupAttachment(RootComponent);
	TableMesh->SetRelativeLocation(FVector(85.f, 0.f, 0.f));
	TableMesh->SetRelativeRotation(FRotator(0.f, 90.f, 0.f));
	TableMesh->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> TableFinder(TEXT("/Game/Art/Props/Gameplay/SM_ArmWrestleTable.SM_ArmWrestleTable"));
	TableMesh->SetStaticMesh(TableFinder.Object);

	TableLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("TableLight"));
	TableLight->SetupAttachment(RootComponent);
	TableLight->SetRelativeLocation(FVector(60.f, 40.f, 200.f));
	TableLight->SetIntensityUnits(ELightUnits::Lumens);
	TableLight->SetIntensity(700.f);
	TableLight->SetAttenuationRadius(450.f);
	TableLight->SetLightColor(FLinearColor(1.f, 0.78f, 0.42f));
	TableLight->SetCastShadows(false);
}

void ADiceDealer::BeginPlay()
{
	Super::BeginPlay();
	FDockNpc::PlayIdle(DealerMesh);
}

bool ADiceDealer::IsOpen() const
{
	const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
	return IslandState && IslandState->CurrentPhase == EDayPhase::Night;
}

void ADiceDealer::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	if (!CanPlay(Player))
	{
		if (Player)
		{
			Tell(Player, TEXT("Zar masasina yaklasmalisin veya sok halindesin."));
		}
		return;
	}
	if (!IsOpen())
	{
		Tell(Player, TEXT("Krupiye: Gunduz zar atilmaz. Gece gel."));
		return;
	}
	Player->Client_OpenMiniGame(this);
}

void ADiceDealer::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	if (!Player)
	{
		return;
	}

	if (Value != 25 && Value != 50 && Value != 100)
	{
		Player->Client_MiniGameFeedback(TEXT("Gecersiz bahis tutari ($25, $50 veya $100 olmali)."), false, false);
		return;
	}
	if (!IsOpen())
	{
		Player->Client_MiniGameFeedback(TEXT("Krupiye: Sabah oldu, zar masasi kapandi."), false, true);
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	const double* ReadyAt = NextRollTime.Find(Player);
	if ((ReadyAt && Now < *ReadyAt) || Now < TableBusyUntil)
	{
		Player->Client_MiniGameFeedback(TEXT("Zarlar henuz durmadi, bir saniye bekle."), false, false);
		return;
	}

	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!Stash)
	{
		return;
	}
	if (!Stash->SpendPersonalCoins(Value))
	{
		Player->Client_MiniGameFeedback(TEXT("Cebindeki para bu bahse yetmiyor."), false, false);
		return;
	}
	NextRollTime.Add(Player, Now + 1.0);
	TableBusyUntil = Now + 1.6; // one throw at a time on the table: no dice reset in the air by the next roll
	for (auto It = NextRollTime.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}

	const int32 PlayerA = FMath::RandRange(1, 6);
	const int32 PlayerB = FMath::RandRange(1, 6);
	const int32 HouseA = FMath::RandRange(1, 6);
	const int32 HouseB = FMath::RandRange(1, 6);
	const int32 House = HouseA + HouseB;
	const int32 Total = PlayerA + PlayerB;
	const bool bDoubleSix = Total == 12;
	const bool bWon = Total > House || bDoubleSix;
	const int32 Payout = bDoubleSix ? Value * 3 : (bWon ? Value * 2 : 0);
	if (Payout > 0)
	{
		Stash->AddPersonalCoins(Payout);
	}

	const FString Roll = FString::Printf(TEXT("Sen %d+%d=%d, kasa %d. "), PlayerA, PlayerB, Total, House);
	const FString Outcome = bDoubleSix ? FString::Printf(TEXT("DUSES! $%d aldin!"), Payout)
		: bWon ? FString::Printf(TEXT("Kazandin! $%d aldin."), Payout)
		: Total == House ? FString::Printf(TEXT("Beraberlikte kasa alir: -$%d"), Value)
		: FString::Printf(TEXT("Kaybettin: -$%d"), Value);
	Player->Client_MiniGameFeedback(Roll + Outcome, bWon, false, true);

	// G-15: the same four dice tumble across the table on every machine and land on the server's faces
	LastRoll.RollId++;
	LastRoll.Faces = {static_cast<uint8>(PlayerA), static_cast<uint8>(PlayerB), static_cast<uint8>(HouseA), static_cast<uint8>(HouseB)};
	LastRoll.Roller = Prisoner;
	LastRoll.bWon = bWon;
	if (const AGameStateBase* GSB = GetWorld()->GetGameState())
	{
		LastRoll.ServerTime = GSB->GetServerWorldTimeSeconds();
	}
	ForceNetUpdate();
	OnRep_LastRoll(); // the host
}

void ADiceDealer::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADiceDealer, LastRoll);
}

int32 ADiceDealer::GetShownFace(int32 DieIndex) const
{
	return bLanded && Flights.IsValidIndex(DieIndex) ? Flights[DieIndex].Face : 0;
}

namespace
{
	// A standard die: +Z 1, +X 2, +Y 3, -Y 4, -X 5, -Z 6 (opposite faces add up to 7)
	const FVector FaceNormals[7] = {FVector::ZeroVector, FVector::UpVector, FVector::ForwardVector, FVector::RightVector,
		-FVector::RightVector, -FVector::ForwardVector, -FVector::UpVector};

	// pip spots on a face, in a 3 x 3 grid (-1..1)
	void PipSpots(int32 N, TArray<FVector2D>& Out)
	{
		Out.Reset();
		switch (N)
		{
		case 1: Out = {FVector2D(0, 0)}; break;
		case 2: Out = {FVector2D(-1, -1), FVector2D(1, 1)}; break;
		case 3: Out = {FVector2D(-1, -1), FVector2D(0, 0), FVector2D(1, 1)}; break;
		case 4: Out = {FVector2D(-1, -1), FVector2D(1, -1), FVector2D(-1, 1), FVector2D(1, 1)}; break;
		case 5: Out = {FVector2D(-1, -1), FVector2D(1, -1), FVector2D(0, 0), FVector2D(-1, 1), FVector2D(1, 1)}; break;
		case 6: Out = {FVector2D(-1, -1), FVector2D(1, -1), FVector2D(-1, 0), FVector2D(1, 0), FVector2D(-1, 1), FVector2D(1, 1)}; break;
		default: break;
		}
	}

	constexpr float RollAirTime = 1.05f;
	constexpr float RollStayTime = 4.5f;
}

FQuat ADiceDealer::FaceUpQuat(int32 Face, float Yaw) const
{
	const FVector N = FaceNormals[FMath::Clamp(Face, 1, 6)];
	return FQuat(FVector::UpVector, FMath::DegreesToRadians(Yaw)) * FQuat::FindBetweenNormals(N, FVector::UpVector);
}

void ADiceDealer::BuildDice()
{
	if (Dice.Num() == 4)
	{
		return;
	}
	UStaticMesh* Cube = DieMesh ? DieMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* Sphere = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (!Cube)
	{
		return;
	}
	TArray<FVector2D> Spots;
	for (int32 i = 0; i < 4; ++i)
	{
		UStaticMeshComponent* D = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("Die%d"), i));
		D->SetStaticMesh(Cube);
		D->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		D->SetupAttachment(RootComponent);
		D->RegisterComponent();
		D->SetUsingAbsoluteLocation(true);
		D->SetUsingAbsoluteRotation(true);
		D->SetUsingAbsoluteScale(true);
		D->SetWorldScale3D(FVector(DieSize / 100.f));
		// player dice ivory, house dice red
		URYTactileFX::Paint(D, i < 2 ? FLinearColor(0.92f, 0.88f, 0.78f) : FLinearColor(0.75f, 0.08f, 0.06f));
		Dice.Add(D);

		UInstancedStaticMeshComponent* Pips = NewObject<UInstancedStaticMeshComponent>(this, *FString::Printf(TEXT("DiePips%d"), i));
		if (Sphere)
		{
			Pips->SetStaticMesh(Sphere);
		}
		Pips->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Pips->SetCastShadow(false);
		Pips->SetupAttachment(D);
		Pips->RegisterComponent();
		URYTactileFX::Paint(Pips, i < 2 ? FLinearColor(0.03f, 0.03f, 0.03f) : FLinearColor(0.95f, 0.95f, 0.9f));
		// the die is a 100 cm cube scaled down: the pips sit in its local space, on every face
		for (int32 Face = 1; Face <= 6; ++Face)
		{
			const FVector N = FaceNormals[Face];
			const FVector U = FMath::Abs(N.Z) > 0.5f ? FVector::ForwardVector : FVector::UpVector;
			const FVector V = FVector::CrossProduct(N, U);
			PipSpots(Face, Spots);
			for (const FVector2D& S : Spots)
			{
				const FVector Local = N * 50.5f + U * (S.X * 26.f) + V * (S.Y * 26.f);
				Pips->AddInstance(FTransform(FRotator::ZeroRotator, Local, FVector(0.17f, 0.17f, 0.17f)));
			}
		}
		DicePips.Add(Pips);
		D->SetVisibility(false, true);
	}
}

void ADiceDealer::OnRep_LastRoll()
{
	// only a new roll throws the dice (a roller leaving changes LastRoll too; a late joiner gets no stale throw)
	const AGameStateBase* GSB = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	const double ServerNow = GSB ? GSB->GetServerWorldTimeSeconds() : 0.0;
	const bool bNew = LastRoll.RollId != SeenRollId && (!GSB || ServerNow - LastRoll.ServerTime < 2.0);
	SeenRollId = LastRoll.RollId;
	if (!bNew || !URYTactileFX::ShowsCosmetics(this) || LastRoll.Faces.Num() < 4 || LastRoll.RollId == 0)
	{
		return;
	}
	BuildDice();
	if (Dice.Num() < 4 || !TableMesh)
	{
		return;
	}
	++LocalRollsShown;
	const FBox Table = TableMesh->Bounds.GetBox();
	const FVector Top(Table.GetCenter().X, Table.GetCenter().Y, Table.Max.Z + DieSize * 0.5f);
	// the player's dice fly in from the player's side, the house's from the dealer
	const FVector DealerSide = (GetActorLocation() - Top).GetSafeNormal2D();
	FVector PlayerSide = -DealerSide;
	if (LastRoll.Roller)
	{
		const FVector Dir = (LastRoll.Roller->GetActorLocation() - Top).GetSafeNormal2D();
		if (!Dir.IsNearlyZero())
		{
			PlayerSide = Dir;
		}
	}
	const FVector Across = FVector::CrossProduct(FVector::UpVector, PlayerSide).GetSafeNormal();
	FRandomStream Rng(LastRoll.RollId * 977 + 3);
	Flights.SetNum(4);
	for (int32 i = 0; i < 4; ++i)
	{
		const bool bHouse = i >= 2;
		const FVector Side = bHouse ? DealerSide : PlayerSide;
		const float Lateral = (i % 2 == 0 ? -1.f : 1.f) * (DieSize * 1.6f + Rng.FRandRange(0.f, 3.f));
		FDieFlight& F = Flights[i];
		F.Face = FMath::Clamp<int32>(LastRoll.Faces[i], 1, 6);
		F.To = Top + Side * Rng.FRandRange(6.f, 14.f) + Across * Lateral;
		F.From = Top + Side * 60.f + Across * Lateral * 0.5f + FVector(0.f, 0.f, 45.f);
		F.StartRot = FQuat(FVector(Rng.FRandRange(-1.f, 1.f), Rng.FRandRange(-1.f, 1.f), Rng.FRandRange(0.2f, 1.f)).GetSafeNormal(), Rng.FRandRange(0.f, 6.28f));
		F.EndRot = FaceUpQuat(F.Face, Rng.FRandRange(-40.f, 40.f) + (bHouse ? 180.f : 0.f));
		F.SpinAxis = FVector::CrossProduct(FVector::UpVector, (F.To - F.From).GetSafeNormal2D()).GetSafeNormal();
		if (F.SpinAxis.IsNearlyZero())
		{
			F.SpinAxis = FVector::ForwardVector;
		}
		F.Spins = Rng.FRandRange(2.f, 3.5f);
		F.BouncesHeard = 0;
		Dice[i]->SetVisibility(true, true);
	}
	bLanded = false;
	RollClock = 0.f;
	URYTactileFX::Sound(this, DiceShakeSound, ERYProcSfx::Rustle, Top, 0.6f, 1.3f);
	AnimateDice(0.f);
	SetActorTickEnabled(true);
}

void ADiceDealer::AnimateDice(float T)
{
	for (int32 i = 0; i < Flights.Num() && i < Dice.Num(); ++i)
	{
		FDieFlight& F = Flights[i];
		UStaticMeshComponent* D = Dice[i];
		if (!D)
		{
			continue;
		}
		const float Delay = (i >= 2 ? 0.12f : 0.f) + 0.04f * (i % 2);
		const float A = FMath::Clamp((T - Delay) / RollAirTime, 0.f, 1.f);
		// a throw that lands, then two shrinking hops while it slides to rest
		const float Slide = 1.f - FMath::Square(1.f - A);
		FVector P = FMath::Lerp(F.From, F.To, Slide);
		const float Throw = FMath::Clamp(A / 0.45f, 0.f, 1.f);
		float Z = FMath::Square(1.f - Throw) * (F.From.Z - F.To.Z);
		const float Hops[2][3] = {{0.45f, 0.75f, 9.f}, {0.75f, 0.92f, 3.f}};
		for (int32 h = 0; h < 2; ++h)
		{
			if (A > Hops[h][0] && A < Hops[h][1])
			{
				const float Ha = (A - Hops[h][0]) / (Hops[h][1] - Hops[h][0]);
				Z = 4.f * Hops[h][2] * Ha * (1.f - Ha);
			}
		}
		P.Z = F.To.Z + Z;
		// each landing clacks
		const int32 Landed = (A >= 0.45f ? 1 : 0) + (A >= 0.75f ? 1 : 0) + (A >= 0.92f ? 1 : 0);
		while (F.BouncesHeard < Landed)
		{
			++F.BouncesHeard;
			URYTactileFX::Sound(this, DiceClackSound, ERYProcSfx::Click, P, 0.9f - 0.2f * F.BouncesHeard, FMath::FRandRange(0.9f, 1.25f));
		}
		const float Tumble = (1.f - Slide) * F.Spins * 2.f * PI;
		const FQuat Q = FQuat(F.SpinAxis, Tumble) * FQuat::Slerp(F.StartRot, F.EndRot, Slide);
		D->SetWorldLocationAndRotation(P, Q);
	}
}

void ADiceDealer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (RollClock < 0.f)
	{
		SetActorTickEnabled(false);
		return;
	}
	RollClock += DeltaSeconds;
	AnimateDice(RollClock);
	if (!bLanded && RollClock > RollAirTime + 0.2f)
	{
		bLanded = true;
		if (Dice.Num() > 0 && Dice[0])
		{
			URYTactileFX::Sound(this, DiceClackSound, ERYProcSfx::Thud, Dice[0]->GetComponentLocation(), 0.5f, 1.4f);
		}
	}
	if (RollClock > RollAirTime + RollStayTime)
	{
		for (UStaticMeshComponent* D : Dice)
		{
			if (D)
			{
				D->SetVisibility(false, true);
			}
		}
		RollClock = -1.f;
		bLanded = false;
		SetActorTickEnabled(false);
	}
}

FText ADiceDealer::GetInteractPrompt_Implementation() const
{
	return FText::FromString(IsOpen() ? TEXT("[E] Kasaya Karsi Zar At") : TEXT("[E] Zar Masasi (Gece Acilir)"));
}
