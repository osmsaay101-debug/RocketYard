#include "Activities/DiceDealer.h"

#include "AI_And_Events/CasinoShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/DockNpc.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/RYLookTypes.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandRig.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace RYDiceTable
{
	// Seconds after the throw
	constexpr float AirTime = 1.05f;       // one pair of dice from the hand until it lies still
	constexpr float PlayerLands = AirTime + 0.08f;
	constexpr float PickedUp = 0.35f;      // the croupier has his dice in the hand
	constexpr float HouseThrows = 0.9f;
	constexpr float AllLand = HouseThrows + AirTime + 0.12f;
	constexpr float ChipsGo = AllLand + 0.15f;
	constexpr float ChipsThere = ChipsGo + 0.45f;
	constexpr float TakeWin = ChipsThere + 0.25f;
	constexpr float RoundTime = TakeWin + 0.35f;

	constexpr double MinShake = 0.4;       // a short click shakes this long too
	constexpr double AnswerTime = 1.5;     // the server's answer to a throw is lost
	constexpr float ChipWidth = 4.3f;
	constexpr float InHandSize = 0.7f;     // of the dice, or they would hide the hand
	constexpr float RackX = 38.f;
	const FName HandBone(TEXT("RightHand"));

	// SM_Casino_Die: +Z 1, +X 2, +Y 3, -Y 4, -X 5, -Z 6 (opposite faces add up to 7)
	const FVector FaceNormals[7] = { FVector::ZeroVector, FVector::UpVector, FVector::ForwardVector, FVector::RightVector,
		-FVector::RightVector, -FVector::ForwardVector, -FVector::UpVector };

	template <typename T>
	T* Load(const FString& Path)
	{
		return LoadObject<T>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}

	UCameraComponent* EyeOf(const ACH_Prisoner* Prisoner)
	{
		TInlineComponentArray<UCameraComponent*> Cameras(Prisoner);
		for (UCameraComponent* Camera : Cameras)
		{
			if (Camera->GetFName() == TEXT("FirstPersonCamera"))
			{
				return Camera;
			}
		}
		return nullptr;
	}

	float Part(float T, float From, float To)
	{
		return FMath::SmoothStep(0.f, 1.f, FMath::Clamp((T - From) / (To - From), 0.f, 1.f));
	}
}

ADiceDealer::ADiceDealer()
{
	bReplicates = true;
	bAlwaysRelevant = true; // it is hidden while the ship is away
	PlayRange = 330.f;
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
	TableLight->SetRelativeLocation(FVector(105.f, 40.f, 212.f)); // G-355: over the middle of the cloth, not before the croupier's face
	TableLight->SetIntensityUnits(ELightUnits::Lumens);
	TableLight->SetIntensity(170.f);
	TableLight->SetAttenuationRadius(450.f);
	TableLight->SetLightColor(FLinearColor(1.f, 0.78f, 0.42f));
	TableLight->SetSpecularScale(0.05f); // G-117, G-168: no white spot on the cloth
	TableLight->SetCastShadows(false);

	DieMesh = RYDiceTable::Load<UStaticMesh>(TEXT("/Game/Art/Ships/Casino/SM_Casino_Die.SM_Casino_Die"));
	HouseDieMesh = RYDiceTable::Load<UStaticMesh>(TEXT("/Game/Art/Ships/Casino/SM_Casino_DieHouse.SM_Casino_DieHouse"));
}

void ADiceDealer::BeginPlay()
{
	Super::BeginPlay();
	PlayRange = FMath::Max(PlayRange, ACasinoGame::RangeOf(*InteractBox)); // G-153: where the prompt shows, he may play
	FDockNpc::PlayIdle(DealerMesh);
	OnRep_TableIndex();
	BuildParts();
	OnRep_Seat();
}

void ADiceDealer::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	GiveCameraBack();
	if (HasAuthority())
	{
		ServerPay();
	}
	Super::EndPlay(EndPlayReason);
}

void ADiceDealer::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADiceDealer, LastRoll);
	DOREPLIFETIME(ADiceDealer, TableIndex);
	DOREPLIFETIME(ADiceDealer, Seat);
}

void ADiceDealer::OnRep_TableIndex()
{
	for (TActorIterator<ACasinoShipBase> It(GetWorld()); It; ++It)
	{
		It->TakeTablesAboard();
	}
}

void ADiceDealer::UseShipTable()
{
	bShipTable = true;
	TableMesh->SetVisibility(false);
	TableMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// over the whole table: the player stands on its far side, about 210 cm from the dealer
	InteractBox->SetRelativeLocation(FVector(90.f, 0.f, 95.f));
	InteractBox->SetBoxExtent(FVector(97.f, 80.f, 95.f));
	PlayRange = FMath::Max(PlayRange, ACasinoGame::RangeOf(*InteractBox));
	if (RollClock < 0.f)
	{
		LayDiceDown();
	}
}

void ADiceDealer::DressDealer(const FRYShipFitRow& Fit)
{
	FDockNpc::DressCroupier(DealerMesh, Fit, 0, 99.5f); // the rim of dice_table in build_ship_casino_g50.py
}

const ACasinoShipBase* ADiceDealer::FindShip() const
{
	for (TActorIterator<ACasinoShipBase> It(GetWorld()); It; ++It)
	{
		return It->HasShip() ? *It : nullptr;
	}
	return nullptr;
}

bool ADiceDealer::IsOpen() const
{
	const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
	const ACasinoShipBase* Ship = FindShip();
	return IslandState && IslandState->CurrentPhase == EDayPhase::Night && (!Ship || Ship->Voyage->IsDocked());
}

FText ADiceDealer::GetInteractPrompt_Implementation() const
{
	return FText::FromString(!IsOpen() ? TEXT("Zar masası (gece açılır)") : Seat.Player ? TEXT("Zar masası dolu") : TEXT("[E] Kasaya karşı zar at"));
}

// ------------------------------------------------------------------------------------------------------------- server

int32 ADiceDealer::CoinsOf(const ACH_Prisoner* Prisoner)
{
	const UCOMP_PrisonerStash* Stash = IsValid(Prisoner) ? Prisoner->GetStashComponent() : nullptr;
	return Stash ? Stash->PersonalBlackMarketCoins : 0;
}

bool ADiceDealer::IsAt(const ACH_Prisoner* Prisoner) const
{
	const URYTactileComponent* Tactile = IsValid(Prisoner) ? Prisoner->GetTactileComponent() : nullptr;
	return Tactile && Tactile->IsWorkingAt(this);
}

void ADiceDealer::SeatChanged()
{
	ForceNetUpdate();
	OnRep_Seat(); // the host
}

void ADiceDealer::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	if (!HasAuthority() || !Prisoner || Prisoner->IsTased() || IsAt(Prisoner))
	{
		return;
	}
	const ACasinoShipBase* Ship = FindShip();
	if (!CanPlay(PC) || (Ship && !Ship->Voyage->IsAboard(Prisoner)))
	{
		Tell(PC, TEXT("Zar masasına yaklaşmalısın."));
		return;
	}
	if (!IsOpen())
	{
		Tell(PC, TEXT("Krupiye: gündüz zar atılmaz, gece gel."));
		return;
	}
	URYTactileComponent* Tactile = Prisoner->GetTactileComponent();
	if (!Tactile || Tactile->GetActiveStation() || Prisoner->IsSeated())
	{
		Tell(PC, TEXT("Önce şimdiki işini bırak."));
		return;
	}
	if (Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish())
	{
		Tell(PC, TEXT("Önce elindekini bırak."));
		return;
	}
	const bool bTaken = IsAt(Seat.Player);
	if (bTaken || GetWorld()->GetTimeSeconds() < BusyUntil)
	{
		Tell(PC, bTaken ? TEXT("Zar masasında başkası oynuyor, bekle.") : TEXT("Zarlar daha dönüyor, bekle."));
		return;
	}
	Seat = FRYDiceSeat();
	Seat.Player = Prisoner; // before the session: it may end again at once
	LastActTime = GetWorld()->GetTimeSeconds();
	if (!Tactile->ServerBeginSession(this))
	{
		Seat.Player = nullptr;
	}
	SeatChanged();
}

void ADiceDealer::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	// Only for the others to see: the dice are in his hand. The throw itself is a choice, it comes with its stake.
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Prisoner || Prisoner != Seat.Player)
	{
		return;
	}
	LastActTime = Now;
	if (Action == ERYTactileAction::Press && !Seat.bShaking && Now >= BusyUntil && Stakes.IsValidIndex(Seat.Stake) && CoinsOf(Prisoner) >= Stakes[Seat.Stake])
	{
		Seat.bShaking = true;
		SeatChanged();
	}
}

void ADiceDealer::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	// Who: the one at the table. Owner and rate are checked by the component.
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Prisoner || Prisoner != Seat.Player)
	{
		return;
	}
	LastActTime = Now;
	const bool bThrow = Choice >= ThrowChoice;
	const int32 StakeIndex = bThrow ? Choice - ThrowChoice : Choice;
	if (Stakes.IsValidIndex(StakeIndex))
	{
		Seat.Stake = static_cast<uint8>(StakeIndex);
		if (bThrow && Now >= BusyUntil) // how often: one throw at a time
		{
			ServerRoll(PC, Prisoner, StakeIndex);
		}
	}
	if (bThrow)
	{
		Seat.bShaking = false;
	}
	SeatChanged();
}

void ADiceDealer::ServerRoll(APC_PrisonerController* PC, ACH_Prisoner* Prisoner, int32 StakeIndex)
{
	// how far: the server's own measure
	if (!CanPlay(PC))
	{
		Prisoner->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::TooFar);
		return;
	}
	if (!IsOpen())
	{
		return; // ServerTick closes the table
	}
	const int32 Bet = Stakes[StakeIndex];
	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (!Stash || !Stash->SpendPersonalCoins(Bet))
	{
		Tell(PC, TEXT("Paran yetmiyor."));
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	BusyUntil = Now + RYDiceTable::RoundTime;

	const int32 PlayerA = FMath::RandRange(1, 6);
	const int32 PlayerB = FMath::RandRange(1, 6);
	const int32 HouseA = FMath::RandRange(1, 6);
	const int32 HouseB = FMath::RandRange(1, 6);
	const int32 House = HouseA + HouseB;
	const int32 Total = PlayerA + PlayerB;
	const bool bDoubleSix = Total == 12;
	const bool bWon = Total > House || bDoubleSix;
	const int32 Back = bDoubleSix ? Bet * 3 : (bWon ? Bet * 2 : 0);
	bOpenRoll = true;
	Payee = FCasinoPayee(Prisoner);
	PayAt = Now + RYDiceTable::AllLand;

	const FString Outcome = bDoubleSix ? FString::Printf(TEXT("Düşeş! Toplam $%d kazandın!"), Back)
		: bWon ? FString::Printf(TEXT("Kazandın! Toplam $%d"), Back)
		: Total == House ? FString::Printf(TEXT("Beraberlikte kasa alır: -$%d"), Bet)
		: FString::Printf(TEXT("Kaybettin: -$%d"), Bet);
	LastRollText = FString::Printf(TEXT("Sen %d+%d=%d, kasa %d. "), PlayerA, PlayerB, Total, House) + Outcome;

	// G-15: the same four dice tumble across the table on every machine and land on the server's faces
	LastRoll.RollId++;
	LastRoll.Faces = { static_cast<uint8>(PlayerA), static_cast<uint8>(PlayerB), static_cast<uint8>(HouseA), static_cast<uint8>(HouseB) };
	LastRoll.Roller = Prisoner;
	LastRoll.bWon = bWon;
	LastRoll.Bet = Bet;
	LastRoll.Payout = Back;
	if (const AGameStateBase* GSB = GetWorld()->GetGameState())
	{
		LastRoll.ServerTime = GSB->GetServerWorldTimeSeconds();
	}
	SetActorTickEnabled(true);
	OnRep_LastRoll(); // the host
}

void ADiceDealer::ServerPay()
{
	if (bOpenRoll)
	{
		bOpenRoll = false;
		ACasinoGame::EndRound(GetWorld(), TEXT("zar"), Payee, LastRoll.Bet, LastRoll.Payout);
	}
}

void ADiceDealer::ServerCutShort()
{
	if (bOpenRoll)
	{
		bOpenRoll = false;
		PayAt = 0.0;
		ACasinoGame::CutRound(GetWorld(), TEXT("zar"), Payee, LastRoll.Bet, LastRoll.Payout);
	}
}

bool ADiceDealer::ServerTick()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now >= PayAt)
	{
		ServerPay();
	}
	if (!Seat.Player)
	{
		return bOpenRoll;
	}
	if (Now < NextWatchTime)
	{
		return true;
	}
	NextWatchTime = Now + 0.25;
	if (!IsAt(Seat.Player))
	{
		Seat = FRYDiceSeat(); // his pawn is gone
		SeatChanged();
	}
	else if (Now >= BusyUntil && (!IsOpen() || Now - LastActTime > IdleSeconds))
	{
		Tell(Cast<APC_PrisonerController>(Seat.Player->GetController()), IsOpen() ? TEXT("Krupiye: oynamıyorsan masayı başkasına bırak.") : TEXT("Gemi kalkıyor, masa kapandı."));
		Seat.Player->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Finished);
	}
	return true;
}

void ADiceDealer::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (PC && GetWorld()->GetTimeSeconds() < PayAt)
	{
		Tell(PC, LastRollText); // left before the dice lay still
	}
	PayAt = 0.0;
	ServerPay();
	if (!IsAt(Seat.Player))
	{
		Seat = FRYDiceSeat();
		SeatChanged();
	}
}

// ------------------------------------------------------------------------------------------------------ every machine

int32 ADiceDealer::GetShownFace(int32 DieIndex) const
{
	return bLanded && Flights.IsValidIndex(DieIndex) ? Flights[DieIndex].Face : 0;
}

FVector ADiceDealer::Spot(float Forward, float Side, float Up) const
{
	if (bShipTable)
	{
		return FVector(92.f + Forward, Side, 95.f + Up); // SM_Boat_Casino_Games: the ring in the middle of the print
	}
	const UStaticMesh* Mesh = TableMesh->GetStaticMesh();
	return FVector(85.f + Forward * 0.5f, Side * 0.5f, (Mesh ? Mesh->GetBoundingBox().Max.Z : 80.0) + Up);
}

FQuat ADiceDealer::FaceUpQuat(int32 Face, float Yaw)
{
	const FVector Normal = RYDiceTable::FaceNormals[FMath::Clamp(Face, 1, 6)];
	return FQuat(FVector::UpVector, FMath::DegreesToRadians(Yaw)) * FQuat::FindBetweenNormals(Normal, FVector::UpVector);
}

void ADiceDealer::PlayAt(USoundBase* Sound, ERYProcSfx Fallback, const FVector& At, float Volume, float Pitch) const
{
	if (!IsHidden())
	{
		URYTactileFX::Sound(this, Sound, Fallback, GetActorTransform().TransformPosition(At), Volume, Pitch);
	}
}

void ADiceDealer::BuildParts()
{
	if (Dice.Num() > 0 || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const auto AddPart = [this](const TCHAR* Name, int32 Index, UStaticMesh* Mesh)
	{
		UStaticMeshComponent* New = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("%s%d"), Name, Index));
		New->SetStaticMesh(Mesh);
		New->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		New->SetCanEverAffectNavigation(false);
		New->SetCullDistance(1500.f);
		New->SetupAttachment(RootComponent);
		New->RegisterComponent();
		return New;
	};
	for (int32 i = 0; i < 4; ++i)
	{
		Dice.Add(AddPart(TEXT("Die"), i, i < 2 ? DieMesh : HouseDieMesh));
	}
	for (int32 i = 0; i < 3; ++i)
	{
		ChipParts.Add(AddPart(TEXT("Chip"), i, nullptr));
		ChipParts[i]->SetVisibility(false);
	}
	for (const int32 Value : Stakes)
	{
		ChipKinds.Add(RYDiceTable::Load<UStaticMesh>(FString::Printf(TEXT("/Game/Art/Ships/Casino/SM_Casino_Chip_%d.SM_Casino_Chip_%d"), Value, Value)));
	}
	LayDiceDown();
}

void ADiceDealer::PlaceDie(int32 Index, const FVector& At, const FQuat& Turn, float Size)
{
	const UStaticMesh* Mesh = Dice[Index]->GetStaticMesh();
	const double Edge = Mesh ? FMath::Max(1.0, Mesh->GetBoundingBox().GetSize().Z) : 5.0;
	Dice[Index]->SetRelativeTransform(FTransform(Turn, At, FVector(DieSize * Size / Edge)));
}

void ADiceDealer::LayDiceDown()
{
	bDiceInHand = false;
	static constexpr float Turned[4] = { 14.f, -22.f, 171.f, 195.f };
	for (int32 i = 0; i < Dice.Num(); ++i)
	{
		const bool bHouse = i >= 2;
		const int32 Face = LastRoll.Faces.IsValidIndex(i) ? LastRoll.Faces[i] : 6 - i;
		PlaceDie(i, Spot(bHouse ? -15.f : 13.f, i % 2 == 0 ? -4.8f : 4.2f, DieSize * 0.5f), FaceUpQuat(Face, Turned[i]));
		Dice[i]->SetVisibility(true);
	}
}

void ADiceDealer::OnRep_Seat()
{
	SetActorTickEnabled(true); // the chip on the cloth, the dice in his hand
}

void ADiceDealer::OnRep_LastRoll()
{
	// only a new roll throws the dice (a roller leaving changes LastRoll too; a late joiner gets no stale throw)
	const AGameStateBase* GSB = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	const double ServerNow = GSB ? GSB->GetServerWorldTimeSeconds() : 0.0;
	const bool bNew = LastRoll.RollId != SeenRollId && (!GSB || ServerNow - LastRoll.ServerTime < 2.0);
	SeenRollId = LastRoll.RollId;
	if (!bNew || LastRoll.RollId == 0 || LastRoll.Faces.Num() < 4 || Dice.Num() < 4)
	{
		return;
	}
	++LocalRollsShown;
	FRandomStream Rng(LastRoll.RollId * 977 + 3);
	Flights.SetNum(4);
	for (int32 i = 0; i < 4; ++i)
	{
		// the player's dice fly out of his hand, the house's from the croupier
		const bool bHouse = i >= 2;
		const float Lateral = (i % 2 == 0 ? -1.f : 1.f) * (DieSize * 1.5f + Rng.FRandRange(0.f, 4.f));
		FDieFlight& F = Flights[i];
		F.Face = FMath::Clamp<int32>(LastRoll.Faces[i], 1, 6);
		F.To = Spot((bHouse ? -1.f : 1.f) * Rng.FRandRange(7.f, 15.f), Lateral, DieSize * 0.5f);
		F.Lay = Dice[i]->GetRelativeLocation();
		F.From = bHouse ? Spot(-66.f, -14.f + Lateral * 0.3f, 24.f) : bDiceInHand ? F.Lay : Spot(62.f, Lateral * 0.5f, 34.f);
		F.StartRot = Dice[i]->GetRelativeRotation().Quaternion();
		F.EndRot = FaceUpQuat(F.Face, Rng.FRandRange(-40.f, 40.f) + (bHouse ? 180.f : 0.f));
		F.SpinAxis = FVector::CrossProduct(FVector::UpVector, (F.To - F.From).GetSafeNormal2D()).GetSafeNormal();
		F.StartSize = bHouse || !bDiceInHand ? 1.f : RYDiceTable::InHandSize;
		F.Delay = (bHouse ? RYDiceTable::HouseThrows : 0.f) + 0.04f * (i % 2);
		F.Spins = Rng.FRandRange(2.f, 3.5f);
		F.BouncesHeard = 0;
		Dice[i]->SetVisibility(true);
	}
	bLanded = bChipsMoved = bDiceInHand = false;
	RollClock = 0.f;
	if (ACH_Prisoner* Me = LocalPlayer.Get(); Me && LastRoll.Roller.Get() == Me)
	{
		bShakingHere = bLetGo = bThrown = false;
		bHasResult = true;
		if (URYFirstPersonHands* Hands = Me->GetFirstPersonHands())
		{
			Hands->PlayGesture(ERYHandGesture::Throw, GetActorTransform().TransformPosition(Spot(10.f, 0.f, 10.f)));
		}
	}
	AnimateDice(0.f);
	SetActorTickEnabled(true);
}

void ADiceDealer::AnimateDice(float T)
{
	for (int32 i = 0; i < Flights.Num() && i < Dice.Num(); ++i)
	{
		FDieFlight& F = Flights[i];
		if (i >= 2 && T < F.Delay)
		{
			// the croupier sweeps his two together and shakes them behind the edge of the table
			const float Up = RYDiceTable::Part(T, 0.05f * (i % 2), RYDiceTable::PickedUp);
			PlaceDie(i, FMath::Lerp(F.Lay, Spot(-72.f, -14.f, 6.f), static_cast<double>(Up)) + FVector(0.0, 0.0, 26.0 * Up * (1.f - Up)), F.StartRot * FQuat(FVector::ForwardVector, Up * 2.5f));
			Dice[i]->SetVisibility(Up < 1.f);
			if (Up >= 1.f && Rattle.TryPlay(GetWorld()->GetTimeSeconds(), 0.1f))
			{
				PlayAt(DiceShakeSound, ERYProcSfx::Click, Spot(-72.f, -14.f, 10.f), 0.3f, FMath::FRandRange(1.0f, 1.35f));
			}
			continue;
		}
		Dice[i]->SetVisibility(true);
		const float A = FMath::Clamp((T - F.Delay) / RYDiceTable::AirTime, 0.f, 1.f);
		// a throw that lands, then two shrinking hops while it slides to rest
		const float Slide = 1.f - FMath::Square(1.f - A);
		FVector P = FMath::Lerp(F.From, F.To, static_cast<double>(Slide));
		const float Thrown = FMath::Clamp(A / 0.45f, 0.f, 1.f);
		double Z = (1.0 - FMath::Square(static_cast<double>(Thrown))) * (F.From.Z - F.To.Z);
		static constexpr float Hops[2][3] = { { 0.45f, 0.75f, 9.f }, { 0.75f, 0.92f, 3.f } };
		for (const float (&Hop)[3] : Hops)
		{
			if (A > Hop[0] && A < Hop[1])
			{
				const float Way = (A - Hop[0]) / (Hop[1] - Hop[0]);
				Z = 4.f * Hop[2] * Way * (1.f - Way);
			}
		}
		P.Z = F.To.Z + Z;
		// each landing clacks
		const int32 Hits = (A >= 0.45f ? 1 : 0) + (A >= 0.75f ? 1 : 0) + (A >= 0.92f ? 1 : 0);
		while (F.BouncesHeard < Hits)
		{
			++F.BouncesHeard;
			PlayAt(DiceClackSound, ERYProcSfx::Click, P, 0.9f - 0.2f * F.BouncesHeard, FMath::FRandRange(0.9f, 1.25f));
		}
		const float Tumble = (1.f - Slide) * F.Spins * 2.f * PI;
		PlaceDie(i, P, FQuat(F.SpinAxis, Tumble) * FQuat::Slerp(F.StartRot, F.EndRot, Slide), FMath::Lerp(F.StartSize, 1.f, FMath::Min(1.f, A * 3.f)));
	}
}

const ACH_Prisoner* ADiceDealer::WhoShakes() const
{
	const ACH_Prisoner* Me = LocalPlayer.Get();
	return Me ? (bShakingHere || bThrown ? Me : nullptr) : Seat.bShaking && IsValid(Seat.Player) ? Seat.Player.Get() : nullptr;
}

void ADiceDealer::ShakeDice(const ACH_Prisoner* Who)
{
	const double T = GetWorld()->GetTimeSeconds();
	const double Swing = FMath::Sin(T * 34.0);
	const UCameraComponent* View = Who == LocalPlayer.Get() && !Who->IsThirdPerson() ? LeaningEye.Get() : nullptr;
	FTransform Palm; // z towards the thumb: the dice look out of the top of the fist
	if (View && Who->GetFirstPersonHands())
	{
		const FTransform InView(FRotator(14.0 * Swing, -8.0, 6.0), FVector(38.0, 9.0, -14.0 + 2.6 * Swing));
		Who->GetFirstPersonHands()->HoldInFist(InView, 1.f, false, 1.2f);
		Palm = InView * View->GetComponentTransform();
	}
	else if (const USkeletalMeshComponent* Body = Who->GetMesh())
	{
		FTransform Grip;
		Palm = Body->GetSocketTransform(RYDiceTable::HandBone);
		if (FRYHandRig::BodyGrip(Body->GetSkeletalMeshAsset(), Grip))
		{
			Palm = Grip * Palm;
		}
	}
	Palm.SetScale3D(FVector::OneVector);
	for (int32 i = 0; i < 2 && i < Dice.Num(); ++i)
	{
		const double Phase = T * (31.0 + 7.0 * i) + i * 2.1;
		const FVector InPalm(0.6 + 0.5 * FMath::Sin(Phase * 1.3), (i == 0 ? 1.5 : -1.7) + 0.4 * FMath::Cos(Phase), 4.4 + 1.3 * FMath::Abs(FMath::Sin(Phase)));
		const FTransform Die = FTransform(FRotator(T * 420.0 + 90.0 * i, T * 310.0, T * 510.0), InPalm) * Palm;
		const FTransform Here = Die.GetRelativeTransform(GetActorTransform());
		PlaceDie(i, Here.GetLocation(), Here.GetRotation(), RYDiceTable::InHandSize);
	}
	bDiceInHand = true;
	if (Dice.Num() > 0 && Rattle.TryPlay(T, 0.1f))
	{
		PlayAt(DiceShakeSound, ERYProcSfx::Click, Dice[0]->GetRelativeLocation(), 0.4f, FMath::FRandRange(1.1f, 1.5f));
	}
}

void ADiceDealer::DrawChips(float T)
{
	if (ChipParts.Num() < 3)
	{
		return;
	}
	const FVector Stake = Spot(35.f, 0.f);
	const FVector Rack = Spot(RYDiceTable::RackX - 92.f, 0.f, 3.f);
	const bool bRound = T >= 0.f;
	const bool bSomebody = LocalPlayer.IsValid() || IsValid(Seat.Player);
	const int32 Kind = bRound ? Stakes.IndexOfByKey(LastRoll.Bet) : LocalPlayer.IsValid() ? StakeChoice : Seat.Stake;
	UStaticMesh* Mesh = ChipKinds.IsValidIndex(Kind) ? ChipKinds[Kind].Get() : nullptr;
	const float Go = RYDiceTable::Part(T, RYDiceTable::ChipsGo, RYDiceTable::ChipsThere);
	const float Take = RYDiceTable::Part(T, RYDiceTable::TakeWin, RYDiceTable::RoundTime);
	const int32 Won = bRound && LastRoll.bWon && LastRoll.Bet > 0 ? LastRoll.Payout / LastRoll.Bet - 1 : 0;
	for (int32 i = 0; i < 3; ++i)
	{
		FVector At = Stake;
		bool bShow = Mesh && (i == 0 ? bRound || bSomebody : i <= Won && Go > 0.f);
		if (bRound && !LastRoll.bWon)
		{
			At = FMath::Lerp(Stake, Rack, static_cast<double>(Go)); // the house takes it
			bShow = bShow && Go < 1.f;
		}
		else if (bRound)
		{
			const FVector Beside = Stake + FVector(0.0, (i == 2 ? -1.0 : 1.0) * (i > 0 ? RYDiceTable::ChipWidth : 0.f), 0.0);
			At = i == 0 ? Stake : FMath::Lerp(Rack, Beside, static_cast<double>(Go));
			At = FMath::Lerp(At, Spot(54.f, 0.f), static_cast<double>(Take)); // and he takes all of them
			bShow = bShow && Take < 1.f;
		}
		if (bShow)
		{
			if (ChipParts[i]->GetStaticMesh() != Mesh)
			{
				ChipParts[i]->SetStaticMesh(Mesh);
			}
			ChipParts[i]->SetRelativeLocationAndRotation(At, FRotator(0.0, 90.0 + 23.0 * i, 0.0));
		}
		ChipParts[i]->SetVisibility(bShow);
	}
	if (bRound && T >= RYDiceTable::ChipsGo && !bChipsMoved)
	{
		bChipsMoved = true;
		PlayAt(URYTactileFX::FindSound(LastRoll.bWon ? TEXT("/Game/Audio/Casino/SFX_Casino_Win.SFX_Casino_Win") : TEXT("/Game/Audio/Casino/SFX_Casino_ChipsSweep.SFX_Casino_ChipsSweep")), ERYProcSfx::Click, Stake, 0.7f, 1.f);
		if (LastRoll.bWon && !IsHidden())
		{
			URYTactileFX::Burst(this, GetActorTransform().TransformPosition(Stake), GetActorUpVector(), FRYBurstParams::Chips(FLinearColor(0.95f, 0.68f, 0.18f), LastRoll.Payout > 2 * LastRoll.Bet ? 18 : 8));
		}
	}
}

bool ADiceDealer::DrawTable(float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	ACH_Prisoner* Me = LocalPlayer.Get();
	if (Me && bShakingHere && bLetGo && Now - ShakeStart >= RYDiceTable::MinShake)
	{
		bShakingHere = bLetGo = false;
		bThrown = true;
		ThrownTime = Now;
		Me->GetTactileComponent()->LocalSendChoice(this, ThrowChoice + StakeChoice); // on the host the roll is here before this returns
	}
	if (bThrown && Now - ThrownTime > RYDiceTable::AnswerTime)
	{
		bThrown = false; // refused
	}

	if (RollClock >= 0.f)
	{
		RollClock += DeltaSeconds;
		AnimateDice(RollClock);
		bLanded = bLanded || RollClock >= RYDiceTable::AllLand;
		if (RollClock >= RYDiceTable::RoundTime)
		{
			RollClock = -1.f;
		}
	}
	else if (const ACH_Prisoner* Who = WhoShakes())
	{
		ShakeDice(Who);
	}
	else if (bDiceInHand)
	{
		LayDiceDown(); // not thrown after all
	}
	DrawChips(RollClock);
	UpdateLean(DeltaSeconds);
	return RollClock >= 0.f || LocalPlayer.IsValid() || LeaningEye.IsValid() || WhoShakes();
}

void ADiceDealer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	bool bGoOn = HasAuthority() && ServerTick();
	if (Dice.Num() > 0)
	{
		bGoOn = DrawTable(DeltaSeconds) || bGoOn;
	}
	SetActorTickEnabled(bGoOn);
}

// --------------------------------------------------------------------------------------------------- the local player

void ADiceDealer::UpdateLean(float DeltaSeconds)
{
	UCameraComponent* View = LeaningEye.Get();
	ACH_Prisoner* Who = View ? Cast<ACH_Prisoner>(View->GetOwner()) : nullptr;
	if (!Who)
	{
		return;
	}
	const bool bPlays = LocalPlayer.Get() == Who;
	LeanAlpha = FMath::FInterpTo(LeanAlpha, bPlays ? 1.f : 0.f, DeltaSeconds, bPlays ? 4.f : 8.f);
	if (Who->IsTased() || Who->IsSeated() || !Who->IsLocallyControlled() || (!bPlays && LeanAlpha < 0.01f))
	{
		GiveCameraBack(); // a knockdown and a seat move the camera themselves
		return;
	}
	// Whoever else placed the camera this frame (crouching) did it without the lean
	const FVector Is = View->GetRelativeLocation();
	const FVector Plain = Is.Equals(LeanWritten, 0.01) ? Is - LeanNow : Is;
	const FVector Cloth = GetActorTransform().TransformPosition(Spot(0.f, 0.f));
	const FVector Ahead = Who->GetActorTransform().InverseTransformVectorNoScale((Cloth - Who->GetActorLocation()).GetSafeNormal2D());
	LeanNow = (Ahead * EyeLean.X - FVector::UpVector * EyeLean.Y) * LeanAlpha;
	LeanWritten = Plain + LeanNow;
	View->SetRelativeLocation(LeanWritten);

	AController* Mind = Who->GetController();
	if (bPlays && TurnLeft > 0.f && Mind)
	{
		TurnLeft -= DeltaSeconds;
		const FRotator Goal = (Cloth - View->GetComponentLocation()).Rotation();
		Mind->SetControlRotation(FMath::RInterpTo(Mind->GetControlRotation(), Goal, DeltaSeconds, 7.f));
	}
}

void ADiceDealer::GiveCameraBack()
{
	if (UCameraComponent* View = LeaningEye.Get())
	{
		if (View->GetRelativeLocation().Equals(LeanWritten, 0.01))
		{
			View->SetRelativeLocation(LeanWritten - LeanNow);
		}
		RemoveTickPrerequisiteActor(View->GetOwner());
	}
	LeaningEye.Reset();
	LeanNow = LeanWritten = FVector::ZeroVector;
	LeanAlpha = TurnLeft = 0.f;
}

void ADiceDealer::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	LocalPlayer = Prisoner;
	bShakingHere = bLetGo = bThrown = bHasResult = false;
	StakeChoice = 0;
	GiveCameraBack(); // of a session just before this one
	LeaningEye = Prisoner ? RYDiceTable::EyeOf(Prisoner) : nullptr;
	if (LeaningEye.IsValid())
	{
		LeanWritten = LeaningEye->GetRelativeLocation();
		TurnLeft = 0.45f;
		AddTickPrerequisiteActor(Prisoner); // the dice in his fist and the lean go by where his camera is in this frame
	}
	SetActorTickEnabled(true);
}

void ADiceDealer::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	LocalPlayer.Reset();
	bShakingHere = bLetGo = bThrown = false;
	SetActorTickEnabled(true); // his eyes go back
}

void ADiceDealer::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (Action == ERYTactileAction::Release)
	{
		bLetGo = bShakingHere;
		return;
	}
	if (RollClock >= 0.f || bShakingHere || bThrown || Stakes.Num() == 0)
	{
		return;
	}
	if (Action == ERYTactileAction::AltPress)
	{
		StakeChoice = (StakeChoice + 1) % Stakes.Num();
		PlayAt(URYTactileFX::FindSound(TEXT("/Game/Audio/Casino/SFX_Casino_Chip_01.SFX_Casino_Chip_01")), ERYProcSfx::Click, Spot(35.f, 0.f), 0.6f, FMath::FRandRange(0.95f, 1.08f));
		Prisoner->GetTactileComponent()->LocalSendChoice(this, StakeChoice);
	}
	else if (Action == ERYTactileAction::Press && CoinsOf(Prisoner) >= Stakes[StakeChoice])
	{
		bShakingHere = true;
		bLetGo = false;
		ShakeStart = GetWorld()->GetTimeSeconds();
	}
}

bool ADiceDealer::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	if (!Stakes.IsValidIndex(StakeChoice))
	{
		return false;
	}
	const int32 Stake = Stakes[StakeChoice];
	const bool bRolls = RollClock >= 0.f;
	const bool bCanPay = CoinsOf(Local) >= Stake;
	Out.Title = INVTEXT("ZAR");
	Out.bPanelAside = true;
	Out.Subtitle = INVTEXT("Kasayı geç: 2 katı\nDüşeş: 3 katı\nBeraberlik kasanın");
	if (bShakingHere || bThrown)
	{
		Out.Status = INVTEXT("Bırakınca atarsın");
	}
	else if (bHasResult && LastRoll.Faces.Num() == 4 && (bRolls || bCanPay))
	{
		const int32 Mine = LastRoll.Faces[0] + LastRoll.Faces[1];
		const int32 House = LastRoll.Faces[2] + LastRoll.Faces[3];
		if (bRolls && RollClock < RYDiceTable::PlayerLands)
		{
			Out.Status = INVTEXT("Zarlar dönüyor...");
		}
		else if (bRolls && RollClock < RYDiceTable::AllLand)
		{
			Out.Status = FText::FromString(FString::Printf(TEXT("Sen %d, kasa atıyor..."), Mine));
		}
		else
		{
			const TCHAR* Word = Mine == 12 ? TEXT("Düşeş!") : LastRoll.bWon ? TEXT("Kazandın!") : Mine == House ? TEXT("Berabere") : TEXT("Kasa aldı");
			Out.Status = FText::FromString(FString::Printf(TEXT("%s  Sen %d, kasa %d: %s$%d"), Word, Mine, House, LastRoll.bWon ? TEXT("+") : TEXT("-"), LastRoll.bWon ? LastRoll.Payout - LastRoll.Bet : LastRoll.Bet));
			Out.StatusTone = LastRoll.bWon ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		}
	}
	else
	{
		Out.Status = bCanPay ? INVTEXT("Fişini seç, zarları salla") : INVTEXT("Paran yetmiyor");
		Out.StatusTone = bCanPay ? ERYTactileHudTone::Neutral : ERYTactileHudTone::Bad;
	}
	Out.Controls.Add(FRYTactileHudControl(RYMouse::Left(), INVTEXT("Basılı tut: salla, bırak: at"), !bRolls && bCanPay));
	Out.Controls.Add(FRYTactileHudControl(RYMouse::Right(), FText::FromString(FString::Printf(TEXT("Fiş: $%d"), Stake))));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Bırak")));
	return true;
}
