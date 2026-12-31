#include "WorkStations/RollingLog.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Animation/SeatGrips.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Core/RY_PersistTypes.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_SeaJunk.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/TreeDebris.h"
#include "WorkStations/Tuktuk.h"

namespace LogLocal
{
	constexpr float LongestStep = 0.1f;
	/** The ends of what rolls on the ground */
	constexpr double Span = 78.0;
	/** A step it still climbs (cm); more is a wall */
	constexpr double MostStep = 24.0;
	/** Two stand here from the middle, one alone in the middle */
	constexpr float Apart = 52.f;

	void Tell(const APawn* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Info)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}

	ACH_Prisoner* LocalPrisoner(const UObject* Context)
	{
		const UWorld* World = Context ? Context->GetWorld() : nullptr;
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		return PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	}

	bool HandsAreFree(const ACH_Prisoner* Who)
	{
		return Who && !Who->IsTased() && !Who->IsGettingUp() && !Who->IsHandsUp() && !Who->IsSeated() && !Who->IsAdminSpectating() && !Who->GetCarriedActor() && !Who->GetHeldFloppingFish();
	}

	FInventoryItemData OneWood()
	{
		FInventoryItemData Log;
		Log.ItemId = FName(TEXT("Wood"));
		Log.DisplayName = FText::FromString(TEXT("Odun"));
		Log.QuotaValue = 1;
		return Log;
	}

	/** Where piece i of a trunk that falls apart lies, from its middle: three in a row, the next ones beside them (X ahead, Y along) */
	FVector PieceAt(int32 i)
	{
		static const FVector2D Places[] = { { 0.0, -52.0 }, { 0.0, 52.0 }, { 42.0, 0.0 }, { -42.0, 0.0 }, { 42.0, 98.0 }, { -42.0, -98.0 } };
		const FVector2D& Place = Places[i % UE_ARRAY_COUNT(Places)];
		return FVector(Place.X + 80.0 * (i / static_cast<int32>(UE_ARRAY_COUNT(Places))), Place.Y, 0.0);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Rules
// ---------------------------------------------------------------------------------------------------------------------

const FRYLogRules& FRYLogRules::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_RollingLog.DT_RollingLog"));
	}
	const UDataTable* Table = Kept.Get();
	const FRYLogRules* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FRYLogRules>(TEXT("Default"), TEXT("RollingLog"), false) : nullptr;
	static const FRYLogRules Built;
	return Row ? *Row : Built;
}

float FRYLogBalance::WobbleAt(double Time, float Seed)
{
	const float T = static_cast<float>(FMath::Fmod(Time, 1000.0)) + Seed * 37.f;
	return (FMath::Sin(1.7f * T) + 0.6f * FMath::Sin(2.9f * T + 1.3f) + 0.4f * FMath::Sin(4.7f * T + 0.4f)) / 2.f;
}

bool FRYLogBalance::Step(const FRYLogRules& Rules, float Speed, float FeetSpeed, float Side, float Wobble, float Dt)
{
	const float Fast = FMath::Clamp(FMath::Abs(Speed) / FMath::Max(1.f, Rules.TopSpeed), 0.f, 1.5f);
	// A small lean the ankles take care of, unless he leans on purpose
	const float Ankles = FMath::Clamp((FMath::Abs(Lean) - Rules.AnkleLean) / FMath::Max(0.05f, Rules.AnkleLean), 0.f, 1.f);
	const float Topple = FMath::Lerp(Rules.ToppleSlow, Rules.ToppleFast, FMath::Min(1.f, Fast)) * (Side == 0.f ? Ankles : 1.f);
	LeanSpeed += (Topple * Lean - Rules.Steadiness * LeanSpeed + Rules.LeanPush * FMath::Clamp(Side, -1.f, 1.f) + Rules.Wobble * Fast * Wobble) * Dt;
	Lean += LeanSpeed * Dt;
	const float Over = FMath::Abs(Speed) - FeetSpeed;
	Behind = FMath::Max(0.f, Behind + (Over > 0.f ? Over / FMath::Max(1.f, Rules.FeetReach) : -0.8f) * Dt);
	return FMath::Abs(Lean) >= 1.f || Behind >= 1.f;
}

float FRYLogBalance::NextSpeed(const FRYLogRules& Rules, float Speed, int32 Riders, float Walk, bool bInStep, float Slope, float Dt)
{
	const float Pull = -Slope * Rules.SlopePull;
	if (Riders <= 0)
	{
		return FMath::FInterpConstantTo(Speed + Pull * Dt, 0.f, Dt, Rules.DragAlone);
	}
	Walk = FMath::Clamp(Walk, -1.f, 1.f);
	if (Walk == 0.f && FMath::Abs(Speed) < 25.f && FMath::Abs(Pull) < Rules.HoldPull)
	{
		return FMath::FInterpConstantTo(Speed, 0.f, Dt, Rules.Brake); // whoever stands still on it holds it, also on a slope that is not too steep
	}
	Speed += Pull * (Walk != 0.f && Pull * Walk < 0.f ? Rules.UphillShare : 1.f) * Dt;
	if (Walk > 0.05f)
	{
		const float Top = (Riders > 1 && bInStep ? Rules.PairTopSpeed : Rules.TopSpeed) * Walk;
		const float More = Rules.Faster * (Riders > 1 && bInStep ? 1.5f : 1.f);
		return Speed < Top ? FMath::Min(Top, Speed + (Speed < 0.f ? Rules.Brake : More) * Dt) : FMath::Max(Top, Speed - Rules.Drag * Dt);
	}
	if (Walk < -0.05f)
	{
		return Speed > 0.f ? FMath::Max(0.f, Speed + Rules.Brake * Walk * Dt) : FMath::FInterpConstantTo(Speed, Rules.BackSpeed * Walk, Dt, Rules.Faster);
	}
	return FMath::FInterpConstantTo(Speed, 0.f, Dt, Rules.Drag);
}

// ---------------------------------------------------------------------------------------------------------------------
// The thing
// ---------------------------------------------------------------------------------------------------------------------

ARollingLog::ARollingLog()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	SetNetUpdateFrequency(30.f);
	PrimaryActorTick.bCanEverTick = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	Solid = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Solid"));
	Solid->SetupAttachment(RootScene);
	Solid->SetRelativeRotation(FRotationMatrix::MakeFromZX(FVector::RightVector, FVector::ForwardVector).Rotator());
	Solid->InitCapsuleSize(static_cast<float>(Radius), static_cast<float>(HalfLength + 8.0));
	Solid->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	Solid->SetCanEverAffectNavigation(false);
	Solid->SetGenerateOverlapEvents(false);

	Spinner = CreateDefaultSubobject<USceneComponent>(TEXT("Spinner"));
	Spinner->SetupAttachment(RootScene);
	Trunk = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Trunk"));
	Trunk->SetupAttachment(Spinner);
	Trunk->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Trunk->SetCanEverAffectNavigation(false);
	Trunk->SetGenerateOverlapEvents(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Model(TEXT("/Game/Art/MainIsland/Nature/SM_Nature_Log.SM_Nature_Log"));
	if (Model.Succeeded())
	{
		Trunk->SetStaticMesh(Model.Object);
		// The model of a loose piece, longer and thicker, its long side across and its middle on the axis it turns round
		const FBoxSphereBounds Of = Model.Object->GetBounds();
		const bool bAlongX = Of.BoxExtent.X >= Of.BoxExtent.Y;
		const double Thick = 2.0 * Radius / FMath::Max(1.0, (bAlongX ? Of.BoxExtent.Y : Of.BoxExtent.X) + Of.BoxExtent.Z);
		const double Long = HalfLength / FMath::Max(1.0, bAlongX ? Of.BoxExtent.X : Of.BoxExtent.Y);
		const FVector Scale(bAlongX ? Long : Thick, bAlongX ? Thick : Long, Thick);
		const FQuat Turn(FVector::UpVector, bAlongX ? UE_HALF_PI : 0.0);
		Trunk->SetRelativeTransform(FTransform(Turn, -Turn.RotateVector(Of.Origin * Scale), Scale));
	}

	for (int32 i = 0; i < NumSeats; ++i)
	{
		USceneComponent* C = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("Seat_%d"), i));
		C->SetupAttachment(RootScene);
		C->SetRelativeLocation(FVector(0.0, SeatAt[i], Radius));
		Seats.Add(C);
	}
}

void ARollingLog::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARollingLog, Wood);
	DOREPLIFETIME(ARollingLog, Motion);
	DOREPLIFETIME(ARollingLog, bSunk);
}

float ARollingLog::ServerTime() const
{
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	return GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : 0.f;
}

ARollingLog* ARollingLog::Lay(UWorld* World, const FTransform& Where, int32 InWood)
{
	if (!World || World->GetNetMode() == NM_Client || InWood <= 0)
	{
		return nullptr;
	}
	FActorSpawnParameters Spawn;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ARollingLog* Log = World->SpawnActor<ARollingLog>(StaticClass(), Where.GetLocation(), FRotator::ZeroRotator, Spawn);
	if (!Log)
	{
		return nullptr;
	}
	Log->Wood = InWood;
	Log->BornAt = World->GetTimeSeconds();
	const FCollisionQueryParams Params = Log->QueryParams();
	const float Along = static_cast<float>(Where.GetRotation().GetForwardVector().Rotation().Yaw);
	bool bLies = false;
	for (const float Turn : { 0.f, 20.f, -20.f, 45.f, -45.f, 90.f })
	{
		const float Yaw = FRotator::NormalizeAxis(Along + Turn - 90.f); // it rolls across its long side
		double Z = 0.0;
		float Tilt = 0.f;
		FHitResult Hit;
		FVector At = Where.GetLocation();
		if (!Log->Ground(At, Yaw, Params, Z, Tilt) || FMath::Abs(Tilt) > 28.f || FMath::Abs(Z - At.Z) > 260.0)
		{
			continue;
		}
		At.Z = Z;
		if (Log->Blocked(At, At + FVector(0.0, 0.0, 1.0), Yaw, Tilt, Params, Hit) || USeaWaterLibrary::IsPointInWater(World, At))
		{
			continue;
		}
		Log->Now_.At = At;
		Log->Now_.Yaw = Yaw;
		Log->Now_.Tilt = Tilt;
		bLies = true;
		break;
	}
	if (!bLies)
	{
		Log->Destroy();
		return nullptr;
	}
	Log->bPlaced = true;
	Log->FreeAt = Log->Now_.At;
	Log->FreeYaw = Log->Now_.Yaw;
	Log->FreeTilt = Log->Now_.Tilt;
	Log->Shown = Log->Now_;
	Log->LastYaw = Log->Now_.Yaw;
	Log->Send(true);
	Log->Show(0.f);

	TArray<ARollingLog*> All;
	for (TActorIterator<ARollingLog> It(World); It; ++It)
	{
		if (!It->bSunk && It->CountRiders() == 0)
		{
			All.Add(*It);
		}
	}
	if (All.Num() > FMath::Max(1, FRYLogRules::Get().MostLogs))
	{
		All.Sort([](const ARollingLog& A, const ARollingLog& B) { return A.BornAt < B.BornAt; });
		All[0]->BreakUp(nullptr);
	}
	return Log;
}

void ARollingLog::BreakUp(ACH_Prisoner* Taker)
{
	if (!HasAuthority() || bSunk || Wood <= 0)
	{
		return;
	}
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Drop(i, FVector(0.0, 0.0, 150.0), TEXT("Kütük dağıldı!"));
	}
	const int32 Count = Wood;
	Wood = 0;
	Multicast_Fx(ERYLogFx::Break, Now_.At, 1.f);
	Solid->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	const FTransform Frame(FRotator(0.f, Now_.Yaw, 0.f), Now_.At);
	const bool bIntoHands = LogLocal::HandsAreFree(Taker);
	for (int32 i = 0; i < Count; ++i)
	{
		if (i == 0 && bIntoHands)
		{
			ACaveOddity::GiveGoods(Taker, LogLocal::OneWood(), true);
			continue;
		}
		FVector At = Frame.TransformPosition(LogLocal::PieceAt(i));
		FVector Up = FVector::UpVector;
		FHitResult Hit;
		if (ARYTreeDebris::FindGround(GetWorld(), At, 60.f, 400.f, Hit, this) && FMath::Abs(Hit.ImpactPoint.Z - Now_.At.Z) < 150.0)
		{
			At = Hit.ImpactPoint;
			Up = Hit.ImpactNormal.Z > 0.6 ? FVector(Hit.ImpactNormal) : Up;
		}
		else
		{
			At = Now_.At - FVector(0.0, 0.0, Radius); // no ground beside it: all on one heap
		}
		const FQuat Lie = FRotationMatrix::MakeFromZY(Up, Frame.TransformVectorNoScale(FRotator(0.f, FMath::FRandRange(-9.f, 9.f), 0.f).RotateVector(FVector::RightVector))).ToQuat();
		if (ACaveOddity* Piece = ACaveOddity::PopGoods(GetWorld(), LogLocal::OneWood(), At + Up * 15.5, FVector::ZeroVector))
		{
			Piece->LayDown(FTransform(Lie, At + Up * 15.5), nullptr);
		}
	}
	SetActorHiddenInGame(true);
	SetLifeSpan(0.5f); // the sound of it is still on its way to the others
}

void ARollingLog::BreakNear(const UWorld* World, const FVector& Where, double Reach)
{
	for (TActorIterator<ARollingLog> It(World); It; ++It)
	{
		if (It->HasAuthority() && It->CountRiders() == 0 && FMath::Abs(It->Now_.Speed) < 60.f && FVector::Dist(It->Now_.At, Where) < Reach)
		{
			It->BreakUp(nullptr);
		}
	}
}

void ARollingLog::AddToSave(const UWorld* World, TArray<FRYSavedGoods>& Out)
{
	for (TActorIterator<ARollingLog> It(World); It; ++It)
	{
		const FTransform Frame(FRotator(0.f, It->Now_.Yaw, 0.f), It->Now_.At);
		for (int32 i = 0; i < It->Wood && !It->bSunk; ++i)
		{
			FRYSavedGoods Saved;
			Saved.Item = LogLocal::OneWood();
			Saved.At = FTransform(Frame.GetRotation(), Frame.TransformPosition(LogLocal::PieceAt(i)));
			Out.Add(Saved);
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Who is on it
// ---------------------------------------------------------------------------------------------------------------------

ARollingLog* ARollingLog::RiddenBy(const ACH_Prisoner* Who)
{
	const USceneComponent* Seat = Who ? Who->GetSeat() : nullptr;
	return Seat ? Cast<ARollingLog>(Seat->GetOwner()) : nullptr;
}

int32 ARollingLog::SeatOf(const ACH_Prisoner* Who) const
{
	const USceneComponent* Seat = Who ? Who->GetSeat() : nullptr;
	return Seat ? Seats.IndexOfByPredicate([Seat](const TObjectPtr<USceneComponent>& Each) { return Each == Seat; }) : INDEX_NONE;
}

ACH_Prisoner* ARollingLog::InSeat(int32 Seat) const
{
	for (USceneComponent* Child : Seats[Seat]->GetAttachChildren())
	{
		if (ACH_Prisoner* Who = Child ? Cast<ACH_Prisoner>(Child->GetOwner()) : nullptr; Who && Who->GetSeat() == Seats[Seat])
		{
			return Who;
		}
	}
	return nullptr;
}

int32 ARollingLog::CountRiders() const
{
	return (InSeat(0) ? 1 : 0) + (InSeat(1) ? 1 : 0);
}

bool ARollingLog::WasUsedNow(AController* Who)
{
	const double Time = GetWorld()->GetTimeSeconds();
	double& Last = LastUse.FindOrAdd(Who, -100.0);
	if (Time - Last < 0.35)
	{
		return true;
	}
	Last = Time;
	return false;
}

bool ARollingLog::LooksAt(const ACH_Prisoner* Who) const
{
	if (!Who)
	{
		return false;
	}
	FVector Start, End;
	Who->GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(LogAim), false, Who);
	return GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) && Hit.GetActor() == this;
}

ARollingLog* ARollingLog::ToMount(const ACH_Prisoner* Who)
{
	if (!LogLocal::HandsAreFree(Who))
	{
		return nullptr;
	}
	FVector Start, End;
	Who->GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(LogMount), false, Who);
	ARollingLog* Log = Who->GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) ? Cast<ARollingLog>(Hit.GetActor()) : nullptr;
	return Log && !Log->bSunk && Log->Wood > 0 && FMath::Abs(Log->GetSpeed()) < 130.f && Log->CountRiders() < NumSeats ? Log : nullptr;
}

void ARollingLog::Mount(ACH_Prisoner* Who)
{
	if (!HasAuthority() || ToMount(Who) != this || WasUsedNow(Who->GetController()))
	{
		return;
	}
	Debug_Mount(Who);
}

void ARollingLog::Debug_Mount(ACH_Prisoner* Who)
{
	const int32 Before = CountRiders();
	if (!HasAuthority() || !LogLocal::HandsAreFree(Who) || Before >= NumSeats)
	{
		return;
	}
	const FVector Look = (Who->GetController() ? Who->GetControlRotation() : Who->GetActorRotation()).Vector();
	if (Before == 0 && FMath::Abs(Now_.Speed) < 130.f && FVector::DotProduct(Look, Ahead(Now_.Yaw)) < 0.0)
	{
		// The first one says which way is ahead: the way he looks. A log is the same from both sides
		Now_.Yaw = FRotator::NormalizeAxis(Now_.Yaw + 180.f);
		Now_.Speed = -Now_.Speed;
		Now_.Tilt = -Now_.Tilt;
		FreeYaw = FRotator::NormalizeAxis(FreeYaw + 180.f);
		FreeTilt = -FreeTilt;
		Shown = Now_;
		LastYaw = Now_.Yaw;
		Spin = -Spin;
		Show(0.f);
	}
	const double Side = FRotator(0.f, Now_.Yaw, 0.f).UnrotateVector(Who->GetActorLocation() - Now_.At).Y;
	const int32 Seat = Before == 1 ? (InSeat(0) ? 1 : 0) : Side < 0.0 ? 0 : 1;
	FRider& R = Riders[Seat];
	R = FRider();
	R.Seed = FMath::FRand();
	R.UpAt = GetWorld()->GetTimeSeconds();
	OutOfStep = 0.f;
	bResting = false;
	StillFor = 0.f;
	Who->GetToolsComponent()->Server_EquipToolSlot(0); // both arms keep the balance
	Who->SitInSeat(Seats[Seat], ERYSeatPose::LogWalk);
	Send(true);
}

void ARollingLog::LeaveKey(ACH_Prisoner* Who)
{
	// Who and where: only somebody who is on it. How often: a key pressed twice gets him up, not up and down again
	const int32 Seat = SeatOf(Who);
	if (!HasAuthority() || Seat == INDEX_NONE || GetWorld()->GetTimeSeconds() - Riders[Seat].UpAt < 0.35)
	{
		return;
	}
	LastUse.Add(Who->GetController(), GetWorld()->GetTimeSeconds());
	HitAt.Add(Who, GetWorld()->GetTimeSeconds() + 0.6);
	const FVector Off = Seats[Seat]->GetComponentLocation() + FVector(0.0, 0.0, 98.0);
	const double Back = Now_.Speed < 0.f ? 1.0 : -1.0; // behind it
	Who->LeaveSeat();
	Who->SetActorLocation(Off, false, nullptr, ETeleportType::TeleportPhysics);
	Who->GetCharacterMovement()->StopMovementImmediately();
	Who->LaunchCharacter(Ahead(Now_.Yaw) * (Back * 190.0 + Now_.Speed * 0.35) + FVector(0.0, 0.0, 240.0), true, true);
}

void ARollingLog::Drop(int32 Seat, const FVector& Way, const TCHAR* Words)
{
	ACH_Prisoner* Who = InSeat(Seat);
	if (!Who)
	{
		return;
	}
	const FVector Off = Seats[Seat]->GetComponentLocation() + FVector(0.0, 0.0, 100.0);
	HitAt.Add(Who, GetWorld()->GetTimeSeconds() + 1.6); // it does not run him over on top of that
	Who->LeaveSeat();
	Who->SetActorLocation(Off, false, nullptr, ETeleportType::TeleportPhysics);
	Who->GetCharacterMovement()->StopMovementImmediately();
	if (Who->IsTased() || !Who->GetSeaJunk() || !Who->GetSeaJunk()->Fling(Way, FRYLogRules::Get().DownSeconds, Words))
	{
		Who->LaunchCharacter(Way, true, true);
	}
}

void ARollingLog::ServerWish(ACH_Prisoner* From, float Walk, float Side)
{
	const int32 Seat = SeatOf(From);
	const double Time = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || Seat == INDEX_NONE || From->IsTased())
	{
		return;
	}
	FRider& R = Riders[Seat];
	R.Budget = FMath::Min(15.f, R.Budget + static_cast<float>(Time - R.BudgetAt) * 40.f);
	R.BudgetAt = Time;
	if (R.Budget < 1.f)
	{
		return;
	}
	R.Budget -= 1.f;
	R.Walk = FMath::IsFinite(Walk) ? FMath::Clamp(Walk, -1.f, 1.f) : 0.f;
	R.Side = FMath::IsFinite(Side) ? FMath::Clamp(Side, -1.f, 1.f) : 0.f;
	R.WishAt = Time;
}

void ARollingLog::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller. How far: the server's own trace. How often: WasUsedNow, and it is gone afterwards
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || !LogLocal::HandsAreFree(Who) || !LooksAt(Who) || CountRiders() > 0 || FMath::Abs(Now_.Speed) > 60.f || WasUsedNow(Interactor))
	{
		return;
	}
	BreakUp(Who);
}

// ---------------------------------------------------------------------------------------------------------------------
// Rolling
// ---------------------------------------------------------------------------------------------------------------------

FCollisionQueryParams ARollingLog::QueryParams() const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(LogRoll), false, this);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It); // people are knocked over, not rolled against
	}
	for (TActorIterator<ACaveOddity> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It);
	}
	return Params;
}

bool ARollingLog::Blocked(const FVector& From, const FVector& To, float Yaw, float Tilt, const FCollisionQueryParams& Params, FHitResult& Out) const
{
	// Only what is higher than a step stops it; what is lower it rolls over (Ground)
	const FQuat Rot = FRotator(0.f, Yaw, 0.f).Quaternion() * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Tilt));
	const FVector Up = Rot.RotateVector(FVector(0.0, 0.0, Radius * 0.5));
	const FCollisionShape Body = FCollisionShape::MakeBox(FVector(Radius * 0.62, HalfLength, Radius * 0.42));
	FCollisionQueryParams Mine = Params;
	bool bHit = GetWorld()->SweepSingleByChannel(Out, From + Up, To + Up, Rot, ECC_Pawn, Body, Mine);
	for (int32 Try = 0; Try < 6 && bHit && ATuktuk::IsPlant(Out.GetComponent()); ++Try)
	{
		Mine.AddIgnoredComponent(Out.GetComponent()); // bushes give way, as they do for the tuktuk
		bHit = GetWorld()->SweepSingleByChannel(Out, From + Up, To + Up, Rot, ECC_Pawn, Body, Mine);
	}
	// Nor does whoever stands on it go through what hangs over it; what he is in already does not hold him
	for (int32 i = 0; i < NumSeats && !bHit; ++i)
	{
		if (!InSeat(i))
		{
			continue;
		}
		const FVector Man = Rot.RotateVector(FVector(0.0, SeatAt[i], 0.0)) + FVector(0.0, 0.0, Radius + 95.0);
		FHitResult Hit;
		if (GetWorld()->SweepSingleByChannel(Hit, From + Man, To + Man, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(20.f, 60.f), Mine) && !Hit.bStartPenetrating && !ATuktuk::IsPlant(Hit.GetComponent()))
		{
			Out = Hit;
			bHit = true;
		}
	}
	return bHit;
}

bool ARollingLog::Ground(const FVector& At, float Yaw, const FCollisionQueryParams& Params, double& OutZ, float& OutTilt) const
{
	const FVector Along = FRotator(0.f, Yaw, 0.f).RotateVector(FVector::RightVector);
	FCollisionResponseParams NoPawns;
	NoPawns.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	double Z[3];
	int32 Found = 0;
	for (int32 i = 0; i < 3; ++i)
	{
		const FVector P = At + Along * (LogLocal::Span * (i - 1));
		FCollisionQueryParams Mine = Params;
		FHitResult Hit;
		bool bHit = false;
		for (int32 Try = 0; Try < 5; ++Try)
		{
			bHit = GetWorld()->SweepSingleByChannel(Hit, P + FVector(0.0, 0.0, LogLocal::MostStep + 14.0), P - FVector(0.0, 0.0, 400.0), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(static_cast<float>(Radius)), Mine, NoPawns);
			if (!bHit || !(ATuktuk::IsPlant(Hit.GetComponent()) || Hit.bStartPenetrating))
			{
				break;
			}
			Mine.AddIgnoredComponent(Hit.GetComponent()); // what it stands in is no ground: Blocked looks after that
			bHit = false;
		}
		Z[i] = bHit ? Hit.Location.Z : At.Z - 400.0;
		Found += bHit ? 1 : 0;
	}
	if (Found == 0)
	{
		return false;
	}
	// One end over an edge: it lies on the other two
	if (Z[0] < At.Z - 390.0) { Z[0] = 2.0 * Z[1] - Z[2]; }
	if (Z[2] < At.Z - 390.0) { Z[2] = 2.0 * Z[1] - Z[0]; }
	OutZ = FMath::Max(Z[1], (Z[0] + Z[2]) * 0.5);
	OutTilt = FMath::Clamp(static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Z[2] - Z[0], 2.0 * LogLocal::Span))), -35.f, 35.f);
	return true;
}

void ARollingLog::SubStep(float Dt, const FCollisionQueryParams& Params)
{
	const FRYLogRules& Rules = FRYLogRules::Get();
	const double Time = GetWorld()->GetTimeSeconds();
	int32 On = 0;
	float Walk = 0.f, Lean = 0.f, Twist = 0.f;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (InSeat(i))
		{
			++On;
			Walk += Riders[i].Walk;
			Lean += Riders[i].Balance.Lean;
			Twist += (i == 0 ? 1.f : -1.f) * Riders[i].Walk; // the end that is walked faster runs ahead
		}
	}
	const bool bInStep = On < 2 || FMath::Abs(Riders[0].Walk - Riders[1].Walk) < 0.5f;
	const bool bAir = FallSpeed != 0.f;
	if (On > 0)
	{
		Walk /= On;
		Lean /= On;
	}
	if (!bAir)
	{
		Now_.Speed = FRYLogBalance::NextSpeed(Rules, Now_.Speed, On, Walk, bInStep, Slope, Dt);
	}
	if (On == 2)
	{
		OutOfStep = FMath::Max(0.f, OutOfStep + (bInStep ? -Dt / Rules.InStepSeconds : FMath::Abs(Now_.Speed) > 40.f ? Dt / Rules.OutOfStepSeconds : 0.f));
	}
	else
	{
		OutOfStep = 0.f;
	}

	// Who falls
	const float Feet = On == 2 && bInStep ? Rules.PairFeetSpeed : Rules.FeetSpeed;
	const FVector Way = Ahead(Now_.Yaw);
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Way);
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (!InSeat(i))
		{
			continue;
		}
		FRYLogBalance& B = Riders[i].Balance;
		const float Shake = FRYLogBalance::WobbleAt(Time, Riders[i].Seed) + (OutOfStep > 0.f ? 2.f * OutOfStep * FMath::Sin(static_cast<float>(Time) * 7.f + i * 3.f) : 0.f);
		if (B.Step(Rules, Now_.Speed, Feet, Riders[i].Side, Shake, Dt))
		{
			const bool bRanAway = B.Behind >= 1.f;
			Drop(i, bRanAway ? Way * (Now_.Speed * 0.25) + FVector(0.0, 0.0, 300.0) : Right * (B.Lean > 0.f ? 260.0 : -260.0) + Way * (Now_.Speed * 0.4) + FVector(0.0, 0.0, 230.0),
				bRanAway ? TEXT("Kütük ayağının altından kaçtı!") : TEXT("Dengeni kaybettin, kütükten düştün!"));
		}
	}
	if (OutOfStep >= 1.f)
	{
		OutOfStep = 0.f;
		for (int32 i = 0; i < NumSeats; ++i)
		{
			Drop(i, Right * (i == 0 ? -260.0 : 260.0) + Way * (Now_.Speed * 0.4) + FVector(0.0, 0.0, 260.0), TEXT("Adımlarınız tutmadı, ikiniz de düştünüz!"));
		}
	}

	// Ahead
	const float Pace = FMath::Clamp(FMath::Abs(Now_.Speed) / 150.f, 0.f, 1.f) * FMath::Sign(Now_.Speed);
	Now_.Turn = bAir ? Now_.Turn : (Lean * Rules.SteerDegrees + Twist * (On == 2 ? 22.f : 0.f)) * Pace;
	if (FMath::Abs(Now_.Speed) > 0.5f)
	{
		float NewYaw = FRotator::NormalizeAxis(Now_.Yaw + Now_.Turn * Dt);
		FVector Goal = FVector(Now_.At) + Ahead(NewYaw) * (Now_.Speed * Dt);
		FHitResult Hit;
		bool bHit = Blocked(Now_.At, Goal, NewYaw, Now_.Tilt, Params, Hit);
		if (bHit && Hit.bStartPenetrating)
		{
			// No room to turn here: straight on or straight back
			NewYaw = Now_.Yaw;
			Goal = FVector(Now_.At) + Ahead(NewYaw) * (Now_.Speed * Dt);
			bHit = Blocked(Now_.At, Goal, NewYaw, Now_.Tilt, Params, Hit);
		}
		if (!bHit)
		{
			Now_.At = Goal;
			Now_.Yaw = NewYaw;
		}
		else
		{
			const float Hard = FMath::Abs(Now_.Speed);
			const FVector Flat = FVector(Hit.Normal.X, Hit.Normal.Y, 0.0).GetSafeNormal();
			if (Hit.bStartPenetrating)
			{
				Now_.At += Flat * FMath::Min(Hit.PenetrationDepth + 0.5f, 5.f); // the turned log would stand in something: it slips out
			}
			else
			{
				Now_.At += (Goal - FVector(Now_.At)) * FMath::Max(0.f, Hit.Time - 0.02f);
				// The end that has hit something stays behind: it turns away from it, so that the next try leads past
				const double End = FVector::DotProduct(Hit.ImpactPoint - FVector(Now_.At), FRotator(0.f, Now_.Yaw, 0.f).RotateVector(FVector::RightVector));
				const float Away = FRotator::NormalizeAxis(Now_.Yaw + (FMath::Abs(End) > 18.0 ? (End > 0.0 ? -6.f : 6.f) * FMath::Sign(Now_.Speed) : 0.f));
				FHitResult Old;
				if (!Blocked(Now_.At, FVector(Now_.At) + FVector(0.0, 0.0, 0.5), Away, Now_.Tilt, Params, Old))
				{
					Now_.Yaw = Away;
				}
				if (ARollingLog* Other = Cast<ARollingLog>(Hit.GetActor()); Other && Hard > 60.f && Other->CountRiders() == 0)
				{
					Other->bResting = false;
					Other->Now_.Speed = static_cast<float>(FVector::DotProduct(Ahead(Other->Now_.Yaw), Ahead(Now_.Yaw))) * Now_.Speed * 0.7f;
				}
			}
			if (Hard > 70.f && Time >= NextThud)
			{
				NextThud = Time + 0.25;
				Multicast_Fx(ERYLogFx::Bump, Hit.ImpactPoint.IsNearlyZero() ? FVector(Now_.At) : FVector(Hit.ImpactPoint), FMath::Clamp(Hard / 400.f, 0.2f, 1.f));
			}
			for (int32 i = 0; i < NumSeats; ++i)
			{
				if (Hard > Rules.WallThrow)
				{
					Drop(i, Ahead(Now_.Yaw) * (Now_.Speed * 0.6) + FVector(0.0, 0.0, 280.0), TEXT("Kütük çarptı, üstünden uçtun!"));
				}
				else if (InSeat(i))
				{
					Riders[i].Balance.Knock((Riders[i].Balance.Lean < 0.f ? -1.f : 1.f) * Hard / 450.f);
				}
			}
			Now_.Speed *= -0.22f;
			if (CountRiders() == 0 && FMath::Abs(Now_.Speed) < 25.f)
			{
				Now_.Speed = 0.f;
				bResting = true; // it leans against it
			}
		}
	}

	// Up and down
	double Z = 0.0;
	float Tilt = 0.f;
	if (!Ground(Now_.At, Now_.Yaw, Params, Z, Tilt))
	{
		Z = Now_.At.Z - 400.0;
		Tilt = Now_.Tilt;
	}
	const double Went = FMath::Abs(Now_.Speed) * Dt;
	const double Gap = Now_.At.Z - Z;
	if (FallSpeed != 0.f || Gap > 4.0 + Went)
	{
		FallSpeed = FMath::Min(FallSpeed + 980.f * Dt, 2500.f); // < 0 = on its way up
		FallSpeed = FallSpeed == 0.f ? 0.01f : FallSpeed;
		Now_.At.Z -= FallSpeed * Dt;
		if (Now_.At.Z <= Z)
		{
			Now_.At.Z = Z;
			if (FallSpeed > 150.f)
			{
				Multicast_Fx(ERYLogFx::Bump, FVector(Now_.At) - FVector(0.0, 0.0, Radius), FMath::Clamp(FallSpeed / 600.f, 0.2f, 1.f));
				for (FRider& R : Riders)
				{
					R.Balance.Knock((R.Balance.Lean < 0.f ? -1.f : 1.f) * FallSpeed / 700.f);
				}
			}
			FallSpeed = 0.f;
		}
	}
	else
	{
		FallSpeed = 0.f;
		if (-Gap > 0.75 * Went + 1.5 && FMath::Abs(Now_.Speed) > Rules.HopFrom && Time >= NextHop)
		{
			// A stone: up it goes
			NextHop = Time + 0.45;
			const float Hard = FMath::Clamp(FMath::Abs(Now_.Speed) / Rules.TopSpeed, 0.3f, 1.4f);
			FallSpeed = -Rules.HopUp * Hard;
			Now_.Speed *= 0.86f;
			for (FRider& R : Riders)
			{
				R.Balance.Knock((FRYLogBalance::WobbleAt(Time, R.Seed) < 0.f ? -1.f : 1.f) * Rules.HopKnock * Hard);
			}
			Multicast_Fx(ERYLogFx::Hop, FVector(Now_.At) - FVector(0.0, 0.0, Radius), Hard);
		}
		Now_.At.Z = Z;
	}
	Now_.Tilt = FMath::FInterpTo(Now_.Tilt, Tilt, Dt, 12.f);

	// It never stays in a rock: where it has room is remembered, and it goes back there when the ground has lifted or tilted it into something
	FHitResult In;
	if (!Blocked(Now_.At, FVector(Now_.At) + FVector(0.0, 0.0, 0.5), Now_.Yaw, Now_.Tilt, Params, In))
	{
		FreeAt = Now_.At;
		FreeYaw = Now_.Yaw;
		FreeTilt = Now_.Tilt;
	}
	else if (FallSpeed == 0.f && !FreeAt.IsZero())
	{
		if (FMath::Abs(Now_.Speed) > 70.f && Time >= NextThud)
		{
			NextThud = Time + 0.25;
			Multicast_Fx(ERYLogFx::Bump, FVector(Now_.At), FMath::Clamp(FMath::Abs(Now_.Speed) / 400.f, 0.2f, 1.f));
		}
		Now_.At = FreeAt;
		Now_.Yaw = FreeYaw;
		Now_.Tilt = FreeTilt;
		Now_.Speed *= -0.22f;
		if (CountRiders() == 0 && FMath::Abs(Now_.Speed) < 25.f)
		{
			Now_.Speed = 0.f;
			bResting = true;
		}
	}
}

void ARollingLog::DebugWalk(int32 Seat, float Dt)
{
	// A calm walker for the tests: he leans towards the goal and back when it gets too much
	FRider& R = Riders[Seat];
	const FVector To = DebugGoal - FVector(Now_.At);
	const float Off = FRotator::NormalizeAxis(static_cast<float>(To.Rotation().Yaw) - Now_.Yaw);
	const float Want = FMath::Clamp(Off / 60.f, -0.4f, 0.4f);
	const float Pull = Want - R.Balance.Lean - 0.45f * R.Balance.LeanSpeed;
	R.Side = FMath::Abs(Pull) > 0.05f ? FMath::Sign(Pull) : 0.f;
	R.Walk = To.Size2D() < 230.0 ? (Now_.Speed > 30.f ? -1.f : 0.f) : Now_.Speed > 300.f || FMath::Abs(R.Balance.Lean) > 0.7f || (FMath::Abs(Off) > 70.f && Now_.Speed > 130.f) ? -1.f : 1.f;
	R.WishAt = GetWorld()->GetTimeSeconds();
}

void ARollingLog::ServerTick(float Dt)
{
	const double Time = GetWorld()->GetTimeSeconds();
	if (bSunk)
	{
		Now_.At.Z -= 55.0 * Dt;
		Send(false);
		return;
	}
	for (int32 i = 0; i < NumSeats; ++i)
	{
		ACH_Prisoner* Who = InSeat(i);
		if (!Who)
		{
			continue;
		}
		if (Who->IsTased())
		{
			Drop(i, FVector(0.0, 0.0, 120.0), TEXT(""));
			continue;
		}
		if (bDebugWalker)
		{
			DebugWalk(i, Dt);
		}
		else if (Who->IsLocallyControlled())
		{
			Riders[i].Walk = FMath::Clamp(static_cast<float>(LocalWish.Y), -1.f, 1.f);
			Riders[i].Side = FMath::Clamp(static_cast<float>(LocalWish.X), -1.f, 1.f);
			Riders[i].WishAt = Time;
		}
		if (Time - Riders[i].WishAt > 0.5)
		{
			Riders[i].Walk = Riders[i].Side = 0.f; // the line is dead
		}
	}
	const int32 On = CountRiders();
	if (On > 0)
	{
		bResting = false;
	}
	if (bResting)
	{
		return; // costs nothing
	}
	const FCollisionQueryParams Params = QueryParams();
	// How much it goes up ahead
	const FVector Way = Ahead(Now_.Yaw);
	FHitResult Front, Rear;
	if (ARYTreeDebris::FindGround(GetWorld(), FVector(Now_.At) + Way * 45.0, 60.f, 200.f, Front, this) && ARYTreeDebris::FindGround(GetWorld(), FVector(Now_.At) - Way * 45.0, 60.f, 200.f, Rear, this))
	{
		const float Goal = FMath::Clamp(static_cast<float>((Front.ImpactPoint.Z - Rear.ImpactPoint.Z) / 90.0), -0.6f, 0.6f);
		Slope = FMath::FInterpTo(Slope, Goal, Dt, 10.f);
	}
	else
	{
		Slope = FMath::FInterpTo(Slope, 0.f, Dt, 6.f);
	}
	Dt = FMath::Min(Dt, LogLocal::LongestStep);
	const int32 Parts = FMath::Clamp(FMath::CeilToInt(Dt / 0.02f), 1, 6);
	for (int32 i = 0; i < Parts; ++i)
	{
		SubStep(Dt / Parts, Params);
	}
	Now_.LeanLeft = InSeat(0) ? Riders[0].Balance.Lean : 0.f;
	Now_.LeanRight = InSeat(1) ? Riders[1].Balance.Lean : 0.f;
	StillFor = CountRiders() == 0 && FMath::Abs(Now_.Speed) < 8.f && FallSpeed == 0.f && FMath::Abs(Slope) < 0.09f ? StillFor + Dt : 0.f;
	if (StillFor > 0.4f || (CountRiders() == 0 && Now_.Speed == 0.f && bResting))
	{
		Now_.Speed = Now_.Turn = 0.f;
		bResting = true;
		Send(true);
		return;
	}
	if (ServerSea())
	{
		return;
	}
	ServerHits();
	Send(false);
}

void ARollingLog::ServerHits()
{
	const FRYLogRules& Rules = FRYLogRules::Get();
	const float Fast = FMath::Abs(Now_.Speed);
	if (Fast < 15.f)
	{
		return;
	}
	const double Time = GetWorld()->GetTimeSeconds();
	const double Sign = FMath::Sign(Now_.Speed);
	const FTransform Here(FRotator(0.f, Now_.Yaw, 0.f), Now_.At);
	const FVector Way = Ahead(Now_.Yaw) * Sign;
	const bool bAlone = CountRiders() == 0;
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(*It);
		AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(*It);
		const FVector Off = Here.InverseTransformPosition(It->GetActorLocation());
		const double Before = Off.X * Sign;
		if ((!Prisoner && !Guard) || (Prisoner && (Prisoner->IsSeated() || Prisoner->IsAdminSpectating() || Prisoner->IsTased())) || Off.Z < -40.0 || Off.Z > 125.0
			|| Before < -12.0 || Before > Radius + 40.0 + Fast * 0.05 || FMath::Abs(Off.Y) > HalfLength + 22.0)
		{
			continue;
		}
		double& Next = HitAt.FindOrAdd(*It, -100.0);
		if (Time < Next)
		{
			continue;
		}
		if (Prisoner && bAlone && Fast <= Rules.StopSpeed && FVector::DotProduct(Prisoner->GetActorForwardVector(), -Way) > 0.35)
		{
			// He stands before it and looks at it: his foot stops it
			Now_.Speed = Now_.Turn = 0.f;
			bResting = true;
			Multicast_Fx(ERYLogFx::Stop, FVector(Now_.At) + Way * Radius, FMath::Clamp(Fast / 260.f, 0.3f, 1.f));
			LogLocal::Tell(Prisoner, FString::Printf(TEXT("Kütüğü durdurdun. %s ile üstüne çık."), *RYUseKeys::Tag(ERYUse::Ride)), ENotifySeverity::Success);
			Send(true);
			return;
		}
		if (Fast < Rules.HitSpeed)
		{
			Next = Time + 0.4;
			It->LaunchCharacter(Way * (Fast + 70.0) + FVector(0.0, 0.0, 60.0), true, true);
			continue;
		}
		Next = Time + 2.0;
		const FVector Out = Way * (Fast * 0.9 + 90.0) + Here.TransformVectorNoScale(FVector(0.0, Off.Y < 0.0 ? -110.0 : 110.0, 0.0)) + FVector(0.0, 0.0, 270.0);
		if (Guard)
		{
			Guard->Fling(Out);
		}
		else if (Prisoner->GetSeaJunk())
		{
			Prisoner->GetSeaJunk()->Fling(Out, Rules.DownSeconds, TEXT("Kütük çarptı! Yoldan çekil."));
		}
		Multicast_Fx(ERYLogFx::Bump, It->GetActorLocation(), 0.8f);
		Now_.Speed *= 0.85f;
		for (FRider& R : Riders)
		{
			R.Balance.Knock((Off.Y < 0.0 ? -1.f : 1.f) * 0.35f);
		}
	}
}

bool ARollingLog::ServerSea()
{
	const double Time = GetWorld()->GetTimeSeconds();
	if (Time < NextSea)
	{
		return false;
	}
	NextSea = Time + 0.15;
	if (Now_.At.Z < -4000.0)
	{
		for (int32 i = 0; i < NumSeats; ++i)
		{
			Drop(i, FVector::ZeroVector, TEXT(""));
		}
		Destroy();
		return true;
	}
	if (!USeaWaterLibrary::IsPointInWater(this, FVector(Now_.At) + FVector(0.0, 0.0, 8.0)))
	{
		return false;
	}
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Drop(i, Ahead(Now_.Yaw) * (Now_.Speed * 0.5) + FVector(0.0, 0.0, 260.0), TEXT("Kütük denize yuvarlandı!"));
	}
	bSunk = true;
	Now_.Speed *= 0.3f;
	Now_.Turn = 0.f;
	Solid->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Multicast_Fx(ERYLogFx::Splash, Now_.At, 1.f);
	SetLifeSpan(3.5f);
	Send(true);
	return true;
}

void ARollingLog::Debug_Roll(float Speed)
{
	if (HasAuthority())
	{
		Now_.Speed = Speed;
		bResting = false;
	}
}

ARollingLog* ARollingLog::Debug_Lay(const UObject* WorldContext, FVector Where, float Yaw, int32 InWood)
{
	return Lay(WorldContext ? WorldContext->GetWorld() : nullptr, FTransform(FRotator(0.f, Yaw, 0.f), Where), InWood);
}

// ---------------------------------------------------------------------------------------------------------------------
// The others, and what one sees
// ---------------------------------------------------------------------------------------------------------------------

void ARollingLog::Send(bool bAtOnce)
{
	Now_.Time = ServerTime();
	Motion = Now_;
	if (bAtOnce)
	{
		ForceNetUpdate();
	}
}

void ARollingLog::OnRep_Motion()
{
	if (!bPlaced)
	{
		bPlaced = true;
		Shown = Motion;
		LastYaw = Motion.Yaw;
	}
}

void ARollingLog::GuestFollow(float Dt)
{
	const float Late = FMath::Abs(Motion.Speed) > 1.f && !bSunk ? FMath::Clamp(ServerTime() - Motion.Time, 0.f, 0.3f) : 0.f;
	const float Yaw = FRotator::NormalizeAxis(Motion.Yaw + Motion.Turn * Late);
	const FVector At = FVector(Motion.At) + Ahead(Motion.Yaw + Motion.Turn * Late * 0.5f) * (Motion.Speed * Late);
	float Off = FRotator::NormalizeAxis(Yaw - Shown.Yaw);
	if (FMath::Abs(Off) > 100.f)
	{
		// Somebody got up from the other side: ahead is the other way now, the log itself has not moved
		Shown.Yaw = LastYaw = FRotator::NormalizeAxis(Shown.Yaw + 180.f);
		Shown.Tilt = -Shown.Tilt;
		Shown.Speed = -Shown.Speed;
		Spin = -Spin;
		Off = FRotator::NormalizeAxis(Yaw - Shown.Yaw);
	}
	const float K = FVector::DistSquared(At, Shown.At) > FMath::Square(400.0) ? 1.f : 1.f - FMath::Exp(-13.f * Dt);
	Shown.At = FMath::Lerp(FVector(Shown.At), At, static_cast<double>(K));
	Shown.Yaw = FRotator::NormalizeAxis(Shown.Yaw + Off * K);
	Shown.Tilt = FMath::Lerp(Shown.Tilt, Motion.Tilt, K);
	Shown.Speed = FMath::Lerp(Shown.Speed, Motion.Speed, K);
	Shown.LeanLeft = FMath::Lerp(Shown.LeanLeft, Motion.LeanLeft, K);
	Shown.LeanRight = FMath::Lerp(Shown.LeanRight, Motion.LeanRight, K);
}

void ARollingLog::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bPlaced || Wood <= 0)
	{
		return;
	}
	for (int32 i = 0; i < NumSeats; ++i)
	{
		ACH_Prisoner* Who = InSeat(i);
		if (Follows[i] != Who)
		{
			if (ACH_Prisoner* Left = Follows[i].Get(); Left && RiddenBy(Left) != this)
			{
				Left->RemoveTickPrerequisiteActor(this);
			}
			Follows[i] = Who;
			if (Who)
			{
				Who->AddTickPrerequisiteActor(this); // he stands on it where it is now, not where it was a frame ago
			}
		}
	}
	LocalWish += DebugHeld;
	if (HasAuthority())
	{
		ServerTick(DeltaSeconds);
		Shown = Now_;
	}
	else
	{
		if (const ACH_Prisoner* Me = LogLocal::LocalPrisoner(this); Me && RiddenBy(Me) == this && GetWorld()->GetTimeSeconds() >= NextWish)
		{
			NextWish = GetWorld()->GetTimeSeconds() + 1.0 / 25.0;
			Me->GetInteractionComponent()->Server_LogWish(static_cast<float>(LocalWish.Y), static_cast<float>(LocalWish.X));
		}
		GuestFollow(DeltaSeconds);
	}
	LocalWish = FVector2D::ZeroVector;
	Show(DeltaSeconds);
}

void ARollingLog::Show(float Dt)
{
	const FRYLogRules& Rules = FRYLogRules::Get();
	const FQuat Lie = FRotator(0.f, Shown.Yaw, 0.f).Quaternion() * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Shown.Tilt));
	const FTransform At(Lie, Shown.At);
	if (!GetActorTransform().Equals(At, 0.01))
	{
		SetActorTransform(At);
	}
	// While it moves nobody walks against it: ServerHits throws them; it is a thing to climb over again when it lies
	const bool bMoves = FMath::Abs(Shown.Speed) > 8.f || CountRiders() > 0;
	const ECollisionResponse Want = bMoves || bSunk ? ECR_Ignore : ECR_Block;
	if (Solid->GetCollisionResponseToChannel(ECC_Pawn) != Want)
	{
		FCollisionQueryParams NotMe(SCENE_QUERY_STAT(LogClear), false, this);
		if (Want == ECR_Ignore || !GetWorld()->OverlapAnyTestByObjectType(Solid->GetComponentLocation(), Solid->GetComponentQuat(), FCollisionObjectQueryParams(ECC_Pawn), Solid->GetCollisionShape(), NotMe))
		{
			Solid->SetCollisionResponseToChannel(ECC_Pawn, Want);
		}
	}
	const bool bLeft = InSeat(0) != nullptr, bRight = InSeat(1) != nullptr;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const float Goal = bLeft && bRight ? (i == 0 ? -LogLocal::Apart : LogLocal::Apart) : (i == 0 ? bLeft : bRight) ? 0.f : (i == 0 ? -LogLocal::Apart : LogLocal::Apart);
		SeatAt[i] = Dt > 0.f ? FMath::FInterpTo(SeatAt[i], Goal, Dt, 4.f) : SeatAt[i];
		// Upright whatever the log lies on, but for his own lean
		const FQuat Stand = FQuat(FVector::ForwardVector, FMath::DegreesToRadians(-Shown.Tilt)) * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(-GetLean(i) * Rules.BodyDegrees));
		Seats[i]->SetRelativeLocationAndRotation(FVector(0.0, SeatAt[i], Radius), Stand);
	}
	const float By = static_cast<float>(FMath::RadiansToDegrees(Shown.Speed * Dt / Radius));
	Spin = FMath::Fmod(Spin + By, 360.f);
	Spinner->SetRelativeRotation(FQuat(FVector::RightVector, FMath::DegreesToRadians(Spin)));
	if (GetNetMode() == NM_DedicatedServer || Dt <= 0.f)
	{
		return;
	}

	ACH_Prisoner* Me = LogLocal::LocalPrisoner(this);
	const bool bMine = Me && RiddenBy(Me) == this;
	if (const float Turned = FRotator::NormalizeAxis(Shown.Yaw - LastYaw); bMine && FMath::Abs(Turned) < 20.f && Turned != 0.f)
	{
		if (AController* C = Me->GetController())
		{
			C->SetControlRotation(C->GetControlRotation() + FRotator(0.f, Turned, 0.f)); // the one on it looks along with it
		}
	}
	LastYaw = Shown.Yaw;

	// It knocks along the ground, louder the faster it is
	const float Fast = FMath::Clamp(FMath::Abs(Shown.Speed) / 400.f, 0.f, 1.3f);
	TurnedSince += FMath::Abs(By);
	if (TurnedSince >= 130.f && Fast > 0.08f && URYTactileFX::ShowsCosmetics(this))
	{
		TurnedSince = 0.f;
		const FVector Under = FVector(Shown.At) - FVector(0.0, 0.0, Radius - 3.0);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Under, 0.10f + 0.32f * Fast, FMath::FRandRange(0.55f, 0.68f));
		if (Fast > 0.45f)
		{
			URYTactileFX::Burst(this, Under - At.GetUnitAxis(EAxis::X) * (24.0 * FMath::Sign(Shown.Speed)) + At.GetUnitAxis(EAxis::Y) * FMath::FRandRange(-70.0, 70.0), FVector::UpVector,
				FRYBurstParams::Dust(FLinearColor(0.42f, 0.35f, 0.25f), FMath::RoundToInt(1.f + 3.f * Fast)));
		}
	}
	if (bMine && Fast > 0.1f)
	{
		URYTactileFX::CameraTremor(Me, 0.05f + 0.10f * Fast);
	}
}

void ARollingLog::Multicast_Fx_Implementation(ERYLogFx What, FVector_NetQuantize Where, float Strength)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const FLinearColor Bark(0.26f, 0.17f, 0.09f);
	switch (What)
	{
	case ERYLogFx::Splash:
		URYTactileFX::Sound(this, URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SC_Fish_Splash.SC_Fish_Splash")), ERYProcSfx::Splash, Where, 1.f, 0.6f);
		URYTactileFX::Burst(this, Where, FVector::UpVector, FRYBurstParams::Splash(26));
		return;
	case ERYLogFx::Break:
		URYTactileFX::Sound(this, URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SC_Wood_Chop.SC_Wood_Chop")), ERYProcSfx::Crack, Where, 0.8f, 0.72f);
		URYTactileFX::Burst(this, Where, FVector::UpVector, FRYBurstParams::Chips(Bark, 14));
		return;
	default:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Where, FMath::Clamp(0.35f + 0.6f * Strength, 0.f, 1.f), What == ERYLogFx::Stop ? 0.95f : FMath::FRandRange(0.62f, 0.78f));
		URYTactileFX::Burst(this, Where, FVector::UpVector, What == ERYLogFx::Stop ? FRYBurstParams::Dust() : FRYBurstParams::Chips(Bark, 6));
		if (ACH_Prisoner* Me = LogLocal::LocalPrisoner(this); Me && RiddenBy(Me) == this)
		{
			URYTactileFX::CameraKick(Me, FVector(0.0, 0.0, What == ERYLogFx::Hop ? 5.0 * Strength : -4.0 * Strength), FRotator(What == ERYLogFx::Hop ? 1.6f * Strength : -2.f * Strength, 0.f, 0.f));
		}
	}
}

float ARollingLog::ViewTilt(const AActor* Who)
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Who);
	const ARollingLog* Log = RiddenBy(Prisoner);
	const int32 Seat = Log ? Log->SeatOf(Prisoner) : INDEX_NONE;
	return Seat == INDEX_NONE ? 0.f : Log->GetLean(Seat) * FRYLogRules::Get().ViewDegrees;
}

void ARollingLog::GetArms(const ACH_Prisoner* Who, FVector OutUpper[2], FVector OutFore[2]) const
{
	const int32 Seat = FMath::Max(0, SeatOf(Who));
	const float Lean = GetLean(Seat);
	const float Wild = FMath::Clamp(FMath::Abs(Lean), 0.f, 1.f);
	const float T = GetWorld()->GetTimeSeconds();
	const FTransform Body = Seats[Seat]->GetComponentTransform();
	for (int32 H = 0; H < 2; ++H)
	{
		const double Side = H == 0 ? -1.0 : 1.0;
		// Out to both sides; the arm of the side he falls away from goes up, and both row the harder the worse it is
		const double Row = FMath::Sin(T * (3.0 + 9.0 * Wild) + H * 2.2) * (0.05 + 0.42 * Wild);
		const double Up = -0.12 - 0.75 * Side * Lean + Row;
		const double Fore = 0.12 + 0.35 * FMath::Cos(T * (3.0 + 9.0 * Wild) + H * 2.2) * (0.2 + Wild);
		OutUpper[H] = Body.TransformVectorNoScale(FVector(Fore * 0.6, Side, Up).GetSafeNormal());
		OutFore[H] = Body.TransformVectorNoScale(FVector(Fore, Side, Up + 0.22 + Row * 0.7).GetSafeNormal());
	}
}

void ARollingLog::FillGrips(const ACH_Prisoner* Who, FRYSeatGrips& Out) const
{
	const int32 Seat = FMath::Max(0, SeatOf(Who));
	const float Lean = GetLean(Seat);
	const float Wild = FMath::Clamp(FMath::Abs(Lean), 0.f, 1.f);
	const float T = GetWorld()->GetTimeSeconds();
	Out = FRYSeatGrips();
	Out.Seat = Seats[Seat]->GetComponentTransform();
	Out.bBody = Out.bArmsOut = true;
	for (int32 H = 0; H < 2; ++H)
	{
		const double Side = H == 0 ? -1.0 : 1.0;
		const double Beat = T * (3.0 + 9.0 * Wild) + H * 2.2;
		// Nearer together than they really are, or nobody would see his own arms wave
		Out.FreeAt[H] = Out.Seat.TransformPosition(FVector(-24.0 + 5.0 * FMath::Cos(Beat) * (0.3 + Wild), Side * 47.0, 128.0 - 17.0 * Side * Lean + FMath::Sin(Beat) * (1.2 + 9.0 * Wild)));
		Out.Shoulder[H] = FVector(-6.0, Side * 21.0, -26.0);
		Out.Pole[H] = FVector(-0.1, Side * 0.7, -0.7);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Words
// ---------------------------------------------------------------------------------------------------------------------

ERYUse ARollingLog::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return ERYUse::Take; // [F] is asked for in UCOMP_PrisonerInteraction::HandleHoldKey (ToMount): one thing, two keys
}

bool ARollingLog::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	OutPlace = GetActorLocation() + FVector(0.0, 0.0, Radius + 6.0);
	return true;
}

FText ARollingLog::GetInteractPrompt_Implementation() const
{
	const ACH_Prisoner* Me = LogLocal::LocalPrisoner(this);
	if (!LogLocal::HandsAreFree(Me) || bSunk || Wood <= 0 || FMath::Abs(Shown.Speed) > 130.f)
	{
		return FText::GetEmpty();
	}
	const int32 On = CountRiders();
	if (On > 0)
	{
		return On < NumSeats ? RYUseKeys::Line(ERYUse::Ride, TEXT("YANINA ÇIK")) : FText::GetEmpty();
	}
	return RYUseKeys::Line(ERYUse::Take, FString::Printf(TEXT("ODUN AL (%d)   %s ÜSTÜNE ÇIK"), Wood, *RYUseKeys::Tag(ERYUse::Ride)));
}

FText ARollingLog::HandsPrompt(const ACH_Prisoner* Who)
{
	const ARollingLog* Log = RiddenBy(Who);
	if (!Log || FMath::Abs(Log->Shown.Speed) > 60.f)
	{
		return FText::GetEmpty(); // the view stays free on the way
	}
	return FText::FromString(FString::Printf(TEXT("[W] YÜRÜ   -   [S] YAVAŞLA   -   [A] SOLA YASLAN   -   [D] SAĞA YASLAN   -   %s İN"), *RYUseKeys::Tag(ERYUse::Ride)));
}
