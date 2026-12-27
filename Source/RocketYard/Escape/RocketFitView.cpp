#include "Escape/RocketFitView.h"

#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Escape/RocketFitRules.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketFitView
{
	// The models of Tools/Blender/build_rocket_fit_g216.py are made for these places
	const TCHAR* const Models[] = {
		TEXT("LegBoard"), TEXT("LegRod"), TEXT("LegSpring"), TEXT("LegPin"), TEXT("TailSheet"), TEXT("Blister"), TEXT("Gate"), TEXT("SillBoard"), TEXT("SillBeam"), TEXT("SillPost"),
		TEXT("LevelBubble"), TEXT("WedgeL"), TEXT("HullBoard"), TEXT("HullSheet"), TEXT("HullCurl"), TEXT("HullHook"), TEXT("NoseBoard"), TEXT("NoseRing1"), TEXT("NoseRing2"), TEXT("NoseRing3"),
		TEXT("NoseRope"), TEXT("NoseHook"), TEXT("PortBoard"), TEXT("PortGlass"), TEXT("PipeBoard"), TEXT("PipeStraight"), TEXT("PipeElbow"), TEXT("PipeTee"), TEXT("PipeFuel_Straight"),
		TEXT("PipeFuel_Elbow"), TEXT("PipeFuel_Tee"), TEXT("OxyBoard"), TEXT("Sponge"), TEXT("Foam_A"), TEXT("Foam_B"), TEXT("Foam_C"), TEXT("LeakBubble"), TEXT("TapeRoll"), TEXT("TapeWrap"),
		TEXT("RollBoard"), TEXT("RollTank"), TEXT("RollLatch"), TEXT("EngineBoard"), TEXT("EngineBlock"), TEXT("Jack"), TEXT("JackScrew"), TEXT("JackHead"), TEXT("TvBoard"), TEXT("TvKnob"),
		TEXT("TvTick"), TEXT("TvLamp"), TEXT("PuffBoard"), TEXT("PuffNozzle"), TEXT("PuffCan"), TEXT("PuffRing") };

	constexpr float SeenFrom = 2500.f; // cm
	const FLinearColor Green(0.08f, 0.8f, 0.16f), Amber(1.f, 0.45f, 0.06f), Red(0.9f, 0.05f, 0.02f), Fuel(1.f, 0.28f, 0.02f);

	/** Board space (cm): Right and Up as the player sees it, Front out of the board to him */
	FVector At(double Front, double Right, double Up) { return FVector(Front, -Right, Up); }
	/** Counterclockwise for the player */
	FQuat Roll(double Degrees) { return FRotator(0.0, 0.0, Degrees).Quaternion(); }

	const FVector Elbow = At(52.0, 22.0, -44.0), LeftElbow = At(52.0, -24.0, -44.0);

	/** The worker's eye is half a metre away: the puffs of URYTactileFX are opaque balls of 10-20 cm and would cover all he sees */
	FRYBurstParams Grit(const FLinearColor& Color, int32 Count)
	{
		FRYBurstParams P = FRYBurstParams::Dust(Color, Count * 2);
		P.bSpheres = false; P.Speed = 70.f; P.Gravity = 700.f; P.Drag = 0.8f; P.Life = 0.5f; P.SizeCm = 0.6f; P.EndSizeScale = 0.4f;
		return P;
	}
	FRYBurstParams Whiff(int32 Count)
	{
		FRYBurstParams P = FRYBurstParams::Steam(Count);
		P.Speed = 150.f; P.Life = 0.5f; P.SizeCm = 0.8f; P.EndSizeScale = 2.2f;
		return P;
	}
}

// ---------------------------------------------------------------------------------------------------------- framing

FVector2D FRocketFraming::HalfView(float Fov, float ScreenAspect, bool bKeepsHeight, float CameraAspect)
{
	const double Wide = FMath::Tan(FMath::DegreesToRadians(Fov * 0.5));
	const double Aspect = FMath::Max(0.1f, ScreenAspect);
	const double Up = bKeepsHeight ? Wide / CameraAspect : Wide / Aspect;
	return FVector2D(Up * Aspect, Up);
}

double FRocketFraming::Distance(const FVector2D& HalfBoard, const FVector2D& HalfSeen, double Nearest)
{
	return FMath::Max(Nearest, 1.04 * FMath::Max(HalfBoard.X / HalfSeen.X, HalfBoard.Y / HalfSeen.Y));
}

FVector2D FRocketFraming::OnScreenOf(const UObject* WorldContext, float Fov)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	const UGameInstance* Game = World ? World->GetGameInstance() : nullptr;
	const APlayerController* Player = Game ? Game->GetFirstLocalPlayerController(World) : nullptr;
	const ULocalPlayer* Local = Player ? Player->GetLocalPlayer() : nullptr;
	FVector2D Size = FVector2D::ZeroVector;
	if (Local && Local->ViewportClient)
	{
		Local->ViewportClient->GetViewportSize(Size);
	}
	const float Aspect = Size.X > 1.0 && Size.Y > 1.0 ? static_cast<float>(Size.X / Size.Y) : 16.f / 9.f;
	const EAspectRatioAxisConstraint Keeps = Local ? Local->AspectRatioAxisConstraint.GetValue() : AspectRatio_MaintainYFOV;
	return HalfView(Fov, Aspect, Keeps == AspectRatio_MaintainYFOV || (Keeps == AspectRatio_MajorAxisFOV && Aspect < 1.f));
}

// ---------------------------------------------------------------------------------------------------------- the actor

ARocketFitView::ARocketFitView()
{
	bReplicates = false;
	SetCanBeDamaged(false);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);

	// The worker's own lamp, over his shoulder: the rocket stands in the dark and most parts are fitted in its shade
	WorkLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("WorkLight"));
	WorkLight->SetupAttachment(RootComponent);
	WorkLight->SetMobility(EComponentMobility::Movable);
	WorkLight->SetRelativeLocation(RocketFitView::At(58.0, -18.0, 30.0));
	WorkLight->SetIntensityUnits(ELightUnits::Candelas);
	WorkLight->SetIntensity(2.2f);
	WorkLight->SetAttenuationRadius(150.f);
	WorkLight->SetLightColor(FLinearColor(1.f, 0.9f, 0.75f));
	WorkLight->SetSpecularScale(0.35f);
	WorkLight->SetSourceRadius(8.f);
	WorkLight->SetCastShadows(false);
	WorkLight->SetVisibility(false);

	auto Load = [this](const FString& Key, const FString& Folder, const FString& Asset)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Finder(*FString::Printf(TEXT("/Game/Art/%s/%s.%s"), *Folder, *Asset, *Asset));
		Pieces.Add(FName(*Key)).Mesh = Finder.Object;
	};
	for (const TCHAR* Name : RocketFitView::Models)
	{
		Load(Name, TEXT("Rocket/Fit"), FString::Printf(TEXT("SM_Fit_%s"), Name));
	}
	Load(TEXT("Hammer"), TEXT("Tactile"), TEXT("SM_Task_Hammer"));
	Load(TEXT("Glove"), TEXT("Tactile"), TEXT("SM_Task_Glove"));
	Load(TEXT("Can"), TEXT("Tactile"), TEXT("SM_Rig_TinCan"));
}

void ARocketFitView::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Settles -= DeltaSeconds;
	if (Shown)
	{
		Step = DeltaSeconds;
		Draw(*Shown, false);
	}
	if (!Shown || (Settles <= 0.f && Noise <= 0.f))
	{
		SetActorTickEnabled(false);
	}
}

void ARocketFitView::ShowWorker(const RYFit::FGame& Game, float DeltaSeconds)
{
	WorkLight->SetVisibility(true);
	Shown.Reset();
	SetActorTickEnabled(false);
	Step = DeltaSeconds;
	Draw(Game, true);
}

void ARocketFitView::ShowOthers(const TSharedPtr<RYFit::FGame>& Game)
{
	WorkLight->SetVisibility(false);
	Shown = Game;
	Settles = 1.5f;
	Step = 0.f;
	if (Shown)
	{
		Draw(*Shown, false);
	}
	SetActorTickEnabled(Shown.IsValid());
}

void ARocketFitView::SetNoise(float Loud, bool bJump)
{
	Noise = Loud;
	if (bJump)
	{
		CanSwing.Kick(FMath::FRandRange(160.f, 300.f));
		CanSway.Kick(FMath::FRandRange(-160.f, 160.f));
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, GetActorLocation(), 0.6f, 1.7f);
	}
	if (Shown && (Noise > 0.f || bJump))
	{
		Settles = FMath::Max(Settles, 1.5f);
		SetActorTickEnabled(true);
	}
}

UStaticMeshComponent* ARocketFitView::Put(const TCHAR* Mesh, const FTransform& Where)
{
	FRocketFitPieces* Kind = Pieces.Find(FName(Mesh));
	if (!Kind || !Kind->Mesh)
	{
		return nullptr;
	}
	if (!Kind->Shown.IsValidIndex(Kind->Used))
	{
		UStaticMeshComponent* New = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		New->SetMobility(EComponentMobility::Movable);
		New->SetupAttachment(RootComponent);
		New->SetStaticMesh(Kind->Mesh);
		New->SetCollisionProfileName(TEXT("NoCollision"));
		New->SetGenerateOverlapEvents(false);
		New->SetCanEverAffectNavigation(false);
		New->SetCastShadow(Kind->Mesh->GetBounds().SphereRadius > 9.f);
		New->SetCullDistance(RocketFitView::SeenFrom);
		New->RegisterComponent();
		Kind->Shown.Add(New);
	}
	UStaticMeshComponent* Piece = Kind->Shown[Kind->Used++];
	Piece->SetRelativeTransform(Where);
	Piece->SetVisibility(true);
	return Piece;
}

void ARocketFitView::Tint(UStaticMeshComponent* Piece, const FLinearColor& Color, float Glow)
{
	if (!Piece)
	{
		return;
	}
	Tinted.Add(Piece);
	UMaterialInstanceDynamic* Own = Piece->GetNumOverrideMaterials() > 0 ? Cast<UMaterialInstanceDynamic>(Piece->GetMaterial(0)) : nullptr;
	Own = Own ? Own : URYTactileFX::Paint(Piece, FLinearColor::White, 1.f);
	if (Own)
	{
		Own->SetVectorParameterValue(TEXT("Color"), Color);
		Own->SetScalarParameterValue(TEXT("Glow"), Glow);
	}
}

void ARocketFitView::PutGlove(const FVector& Grip, const FVector& Thumb, const FVector& Elbow, bool bLeft)
{
	// the glove's bar is its Z; its arm leaves 27 degrees beside its X
	const float Side = bLeft ? -1.f : 1.f;
	const FVector Up = Thumb.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector Arm = Elbow - Grip;
	const FQuat Turn = FRotationMatrix::MakeFromZX(Up, Arm - Up * (Arm | Up)).ToQuat() * FRotator(0.f, 27.1f * Side, 0.f).Quaternion();
	Put(TEXT("Glove"), FTransform(Turn, Grip, FVector(1.f, Side, 1.f)));
}

void ARocketFitView::PutHammer(const FVector& Contact, const FVector& Strike, const FVector& HandleTo, double Lift)
{
	// the model strikes along -X, its handle goes down to the player's right; it swings about the hand at the handle's end
	const FVector Handle = RocketFitView::At(0.30, 0.70, -0.65).GetSafeNormal();
	const FVector Head(5.1, 0.0, 0.0);
	const FVector Pivot = Head + Handle * 24.0;
	const FQuat Swing(FVector(0.0, 0.65, -0.70).GetSafeNormal(), 0.65 * Lift);
	const FTransform Struck(Swing, Pivot - Swing.RotateVector(Pivot));
	const FQuat Turn = FRotationMatrix::MakeFromXZ(Strike, HandleTo).ToQuat() * FRotationMatrix::MakeFromXZ(-FVector::ForwardVector, Handle).ToQuat().Inverse();
	const FTransform Pose = Struck * FTransform(Turn, Contact);
	Put(TEXT("Hammer"), Pose);
	PutGlove(Pose.TransformPosition(Head + Handle * 17.0), Pose.GetRotation().RotateVector(-Handle), RocketFitView::Elbow);
}

float ARocketFitView::Slide(float& Now, double Goal, float Speed) const
{
	Now = bFresh ? static_cast<float>(Goal) : FMath::FInterpTo(Now, static_cast<float>(Goal), Step, Speed);
	return Now;
}

void ARocketFitView::Draw(const RYFit::FGame& Game, bool bHands)
{
	for (TPair<FName, FRocketFitPieces>& Kind : Pieces)
	{
		Kind.Value.Used = 0;
	}
	Tinted.Reset();
	Clock += Step;
	if (Game.Number != Board)
	{
		Board = Game.Number;
		Eyes = FEyes();
		bFresh = true;
	}
	switch (Game.Number)
	{
	case 1: DrawSpring(Game, bHands); break;
	case 2: DrawBlister(Game, bHands); break;
	case 3: DrawWedge(Game, bHands); break;
	case 4: DrawStretch(Game, bHands); break;
	case 5: DrawLower(Game, bHands); break;
	case 6: DrawPorthole(Game, bHands); break;
	case 7: DrawPipes(Game, bHands); break;
	case 8: DrawLeak(Game, bHands); break;
	case 9: DrawRoll(Game, bHands); break;
	case 10: DrawJacks(Game, bHands); break;
	case 11: DrawTune(Game, bHands); break;
	case 12: DrawPuff(Game, bHands); break;
	default: break;
	}

	// the can at the corner tells how loud it is
	CanTimer -= Step;
	if (Noise > 0.f && CanTimer <= 0.f)
	{
		CanTimer = FMath::Lerp(0.4f, 0.07f, Noise) * FMath::FRandRange(0.7f, 1.3f);
		const float Hard = FMath::Lerp(20.f, 320.f, Noise * Noise);
		CanSwing.Kick(FMath::FRandRange(-1.f, 1.f) * Hard);
		CanSway.Kick(FMath::FRandRange(-0.7f, 0.7f) * Hard);
		if (Noise > 0.2f)
		{
			URYTactileFX::SoundThrottled(this, CanSound, 0.09f, nullptr, ERYProcSfx::Click, GetActorLocation(), 0.1f + 0.35f * Noise, FMath::FRandRange(1.5f, 2.1f));
		}
	}
	CanSwing.Update(0.f, Step, 1.8f, 0.09f);
	CanSway.Update(0.f, Step, 1.7f, 0.09f);
	Put(TEXT("Can"), FTransform(FRotator(FMath::Clamp(CanSwing.Value, -5.f, 50.f), 0.f, FMath::Clamp(CanSway.Value, -28.f, 28.f)), RocketFitView::At(6.0, -30.5, 18.0)));

	bFresh = false;
	for (TPair<FName, FRocketFitPieces>& Kind : Pieces)
	{
		for (int32 i = 0; i < Kind.Value.Shown.Num(); ++i)
		{
			UStaticMeshComponent* Piece = Kind.Value.Shown[i];
			if (i >= Kind.Value.Used)
			{
				Piece->SetVisibility(false);
			}
			else if (Piece->GetNumOverrideMaterials() > 0 && !Tinted.Contains(Piece))
			{
				Piece->EmptyOverrideMaterials(); // the model's own look again
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------------- the games

void ARocketFitView::DrawSpring(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FSpring& G = static_cast<const RYFit::FSpring&>(Game);
	const bool bDone = G.IsDone();
	const int32 I = FMath::Min(G.First(), G.Num - 1);
	const double Rod = bDone ? 0.0 : G.Rod;
	Put(TEXT("LegBoard"), FTransform::Identity);
	Put(TEXT("LegRod"), FTransform(At(2.5, 0.0, Rod)));
	constexpr double Cap = 19.5;
	Put(TEXT("LegSpring"), FTransform(FQuat::Identity, At(2.5, 0.0, Cap), FVector(1.0, 1.0, (Cap - Rod - 10.0) / 20.0)));
	// the pin's tip: outside, then a third deeper with every blow
	const double Tip = FMath::Lerp(5.4, -2.6, static_cast<double>(Slide(Eyes.Share[I], bDone ? 1.0 : G.Done[I], 30.f)));
	const bool bFits = FMath::Abs(Rod) <= RYFit::FSpring::Fit;
	UStaticMeshComponent* Pin = Put(TEXT("LegPin"), FTransform(At(Tip, 0.0, 0.0)));
	if (bHands && !bDone && bFits)
	{
		Tint(Pin, Green, 0.6f); // now
	}
	if (!bHands || bDone)
	{
		return;
	}
	if (G.bLeft)
	{
		PutGlove(At(5.5, 0.0, Rod - 24.0), At(0.0, 1.0, 0.0), LeftElbow, true);
	}
	else
	{
		PutGlove(At(9.0, G.HX * 0.3 - 6.0, -17.0 + G.HY * 0.2), At(0.0, 1.0, 0.0), LeftElbow, true);
	}
	const double Lift = G.Swing < 0.08 ? 0.0 : FMath::Min(1.0, (G.Swing - 0.08) * 5.0);
	Slide(Eyes.Swing, Lift, 60.f);
	PutHammer(At(Tip + 9.4, 0.0, 0.0), At(-1.0, 0.0, 0.0), At(0.3, 0.7, -0.65), Eyes.Swing);
}

void ARocketFitView::DrawBlister(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FBlister& G = static_cast<const RYFit::FBlister&>(Game);
	const bool bDone = G.IsDone();
	const int32 I = FMath::Min(G.First(), G.Num - 1);
	Put(TEXT("TailSheet"), FTransform::Identity);
	for (int32 K = 0; K < 3; ++K)
	{
		const bool bOpen = !bDone && G.Gate[I] == K;
		Slide(Eyes.Aside[K], bOpen ? 1.0 : 0.0, 9.f);
		const FQuat Side = Roll(K == 0 ? -90.0 : K == 1 ? 90.0 : 0.0);
		const FVector Where = K == 0 ? At(1.4, 29.5, 0.0) : K == 1 ? At(1.4, -29.5, 0.0) : At(1.4, 0.0, 16.5);
		UStaticMeshComponent* Flap = Put(TEXT("Gate"), FTransform(Side * FRotator(-118.0 * Eyes.Aside[K], 0.0, 0.0).Quaternion(), Where));
		if (bOpen && bHands)
		{
			Tint(Flap, Green, 0.4f + 0.2f * FMath::Sin(static_cast<float>(Clock) * 5.f));
		}
	}
	if (!bDone)
	{
		// it is squeezed where the palm is, and those that wait lie flat until it is their turn
		const double Speed = FVector2D(G.VX, G.VY).Size();
		const double Long = 1.0 + FMath::Min(0.35, Speed / 160.0);
		const double Way = FMath::RadiansToDegrees(FMath::Atan2(G.VY, G.VX));
		const double Wobble = 1.0 + 0.05 * FMath::Sin(Clock * 9.0);
		Put(TEXT("Blister"), FTransform(Roll(Speed > 2.0 ? Way : 0.0), At(0.6, G.X, G.Y), FVector(Wobble, Long, 1.0 / Long)));
	}
	if (bHands && !bDone)
	{
		Slide(Eyes.Swing, G.bLeft ? 1.7 : 5.5, 22.f);
		PutGlove(At(Eyes.Swing + 1.0, G.HX, G.HY), At(0.15, -0.2, 1.0), Elbow);
	}
}

void ARocketFitView::DrawWedge(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FWedge& G = static_cast<const RYFit::FWedge&>(Game);
	const bool bDone = G.IsDone();
	const double Left = Slide(Eyes.Aside[0], bDone ? 0.0 : G.End[0], 26.f), Right = Slide(Eyes.Aside[1], bDone ? 0.0 : G.End[1], 26.f);
	constexpr double Mark = 4.0, Out = 4.0, GroundTop = -17.0, WedgeHigh = 8.4, WedgeLong = 13.0;
	Put(TEXT("SillBoard"), FTransform::Identity);
	const FQuat Tilt = Roll(FMath::RadiansToDegrees(FMath::Atan2(Right - Left, RYFit::FWedge::WedgeX * 2.0)));
	const FTransform Beam(Tilt, At(Out, 0.0, Mark + (Left + Right) * 0.5));
	Put(TEXT("SillBeam"), Beam);
	Put(TEXT("LevelBubble"), FTransform(Tilt, Beam.TransformPosition(At(4.35, FMath::Clamp((Right - Left) * 1.1, -6.4, 6.4), 0.4))));
	double Struck[2] = {};
	for (int32 S = 0; S < 2; ++S)
	{
		const double Way = S == 0 ? -1.0 : 1.0;
		// the post hangs from the beam's end; the wedge is as far under it as its foot is high
		const double Foot = Mark + (S == 0 ? Left : Right) - 2.5 - 10.5;
		Put(TEXT("SillPost"), FTransform(At(Out, Way * RYFit::FWedge::WedgeX, Foot)));
		const double Thick = FMath::Clamp((Foot - GroundTop) / WedgeHigh, 0.02, 1.0);
		const double Middle = RYFit::FWedge::WedgeX + (0.5 - Thick) * WedgeLong;
		Struck[S] = Middle + WedgeLong * 0.5;
		Put(TEXT("WedgeL"), FTransform(FQuat::Identity, At(Out, Way * Middle, GroundTop), FVector(1.0, -Way, 1.4)));
	}
	if (!bHands || bDone)
	{
		return;
	}
	const double Way = G.Side == 0 ? -1.0 : 1.0;
	Slide(Eyes.Share[0], Way, 14.f);
	const double Lift = G.bLeft ? 0.25 + 0.65 * G.Drawn : G.Swing < 0.1 ? 0.0 : 0.3;
	Slide(Eyes.Swing, Lift, G.Swing < 0.1 ? 60.f : 16.f);
	// from the front and the side: straight from the side the hand would be out of the picture
	PutHammer(At(Out + 3.4, Way * (Struck[G.Side] - 0.6), GroundTop + 5.0), At(-0.62, -Way * 0.78, 0.0), At(0.70, -Way * 0.62, 0.30), Eyes.Swing);
}

void ARocketFitView::DrawStretch(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FStretch& G = static_cast<const RYFit::FStretch&>(Game);
	const bool bDone = G.IsDone();
	const double Edge = bDone ? RYFit::FStretch::RibAt(G.Num - 1) + 0.6 : G.Edge, Tilt = bDone ? 0.0 : G.Sheet * 0.7;
	Put(TEXT("HullBoard"), FTransform::Identity);
	const FQuat Skew = Roll(FMath::RadiansToDegrees(FMath::Atan2(Tilt, 40.0)));
	Put(TEXT("HullSheet"), FTransform(Skew, At(2.5, RYFit::FStretch::From, 0.0), FVector(1.0, FMath::Max(0.05, (Edge - RYFit::FStretch::From) / 10.0), 1.0)));
	const FVector Curl = At(4.5, Edge + 2.0, Tilt);
	Put(TEXT("HullCurl"), FTransform(Skew, Curl));
	for (int32 K = 0; K < G.Num; ++K)
	{
		const bool bOn = bDone || G.Done[K] >= 1;
		const float In = Slide(Eyes.Share[K], bOn ? 1.0 : 0.0, 18.f);
		if (bOn)
		{
			Put(TEXT("HullHook"), FTransform(At(FMath::Lerp(9.0, 3.4, static_cast<double>(In)), RYFit::FStretch::RibAt(K), 0.0)));
		}
	}
	if (!bHands || bDone)
	{
		return;
	}
	// the next hook waits before its rib and lights up when the edge is under it
	const int32 I = G.First();
	const double Over = G.Edge - RYFit::FStretch::RibAt(I);
	UStaticMeshComponent* Hook = Put(TEXT("HullHook"), FTransform(FRotator(-35.0, 0.0, 0.0), At(9.0, RYFit::FStretch::RibAt(I), 0.0)));
	if (G.bLeft && Over >= 0 && Over <= RYFit::FStretch::Window && FMath::Abs(G.Sheet) <= RYFit::FStretch::Level)
	{
		Tint(Hook, Green, 1.2f);
	}
	PutGlove(Curl + (G.bLeft ? At(4.2, 0.0, 0.0) : At(8.0, (G.HX - G.Edge) * 0.4, (G.HY - Tilt) * 0.6)), At(0.0, 0.0, 1.0), LeftElbow, true);
}

void ARocketFitView::DrawLower(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FLower& G = static_cast<const RYFit::FLower&>(Game);
	static const TCHAR* const Rings[] = { TEXT("NoseRing1"), TEXT("NoseRing2"), TEXT("NoseRing3") };
	Put(TEXT("NoseBoard"), FTransform::Identity);
	const int32 I = G.First();
	for (int32 K = 0; K < I && K < 3; ++K)
	{
		Put(Rings[K], FTransform(At(0.0, 0.0, RYFit::FLower::Bottom + RYFit::FLower::Ring * K)));
	}
	constexpr double Pulley = 19.0;
	if (I >= 3)
	{
		return;
	}
	const FVector Load = At(0.0, G.X, G.Y);
	const FVector Hang = Load + FVector(0.0, 0.0, RYFit::FLower::Ring + 1.0), Over = At(0.0, G.Hook, Pulley + 3.0);
	const FQuat Lean = Roll(FMath::RadiansToDegrees(FMath::Atan2(G.X - G.Hook, 22.0)) * 0.6);
	Put(Rings[I], FTransform(Lean, Load));
	Put(TEXT("NoseHook"), FTransform(Lean, Hang));
	Put(TEXT("NoseRope"), FTransform(FRotationMatrix::MakeFromZX(Over - Hang, FVector::ForwardVector).ToQuat(), Hang + (Over - Hang).GetSafeNormal() * 2.0, FVector(1.0, 1.0, FMath::Max(0.1, (Over - Hang).Size() / 10.0))));
	if (bHands)
	{
		// both hands at the rope's end, beside the picture
		const double Pull = FMath::Fmod(G.Y * 0.5 + 100.0, 3.0);
		PutGlove(At(16.0, 20.0 + G.Hook * 0.4, -3.0 - Pull), FVector::UpVector, Elbow);
		PutGlove(At(17.0, 21.0 + G.Hook * 0.4, -10.0 + Pull), FVector::UpVector, LeftElbow, true);
	}
}

void ARocketFitView::DrawPorthole(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FPorthole& G = static_cast<const RYFit::FPorthole&>(Game);
	Put(TEXT("PortBoard"), FTransform::Identity);
	for (int32 K = 0; K < G.Num; ++K)
	{
		const bool bIn = G.Done[K] >= 1;
		const double Front = FMath::Lerp(bIn || G.Held == K ? 5.0 : 6.0, 1.0, bIn ? 1.0 : FMath::Min(1.0, G.In[K]));
		const float Now = Slide(Eyes.Share[K], Front, 24.f);
		const FQuat Turn = Roll(bIn ? 0.0 : G.Angle[K]);
		Put(TEXT("PortGlass"), FTransform(Turn, At(Now, RYFit::FPorthole::SeatX(K), 0.0)));
		if (bHands && G.Held == K)
		{
			const double Shake = G.bRight ? 0.12 * FMath::Sin(Clock * 60.0) : 0.0;
			PutGlove(At(Now + 2.8, RYFit::FPorthole::SeatX(K) + Shake, 0.0), Turn.RotateVector(At(0.0, 1.0, 0.0)), Elbow);
		}
	}
	if (bHands && G.Held < 0 && !G.IsDone())
	{
		PutGlove(At(9.0, G.HX, G.HY), At(0.0, 0.3, 1.0), Elbow);
	}
}

void ARocketFitView::DrawPipes(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FPipes& G = static_cast<const RYFit::FPipes&>(Game);
	static const TCHAR* const Kinds[] = { TEXT("PipeStraight"), TEXT("PipeElbow"), TEXT("PipeTee") };
	static const TCHAR* const Insides[] = { TEXT("PipeFuel_Straight"), TEXT("PipeFuel_Elbow"), TEXT("PipeFuel_Tee") };
	Put(TEXT("PipeBoard"), FTransform::Identity);
	for (int32 C = 0; C < RYFit::FPipes::Cells; ++C)
	{
		// it turns the short way on, never back
		const float Goal = static_cast<float>(G.Turn[C]) * -90.f;
		const float Now = bFresh ? Goal : FMath::FixedTurn(Eyes.Share[C], Goal, 700.f * Step);
		Eyes.Share[C] = Now;
		const FTransform Where(Roll(Now), At(1.0, RYFit::FPipes::CellX(C), RYFit::FPipes::CellY(C)));
		Put(Kinds[G.Kind[C]], Where);
		int32 Order = INDEX_NONE;
		for (int32 K = 0; K < G.NumRun; ++K)
		{
			Order = G.Run[K] == C ? K : Order;
		}
		UStaticMeshComponent* Glass = Put(Insides[G.Kind[C]], Where);
		const float Full = Order == INDEX_NONE ? 0.f : Order == G.NumRun - 1 && !G.IsDone() ? FMath::Min(1.f, static_cast<float>(G.Fill) * 1.6f) : 1.f;
		Tint(Glass, FMath::Lerp(FLinearColor(0.01f, 0.012f, 0.014f), Fuel, Full), 0.02f + 1.6f * Full);
	}
	if (bHands && !G.IsDone())
	{
		const double Press = G.bLeft || G.bRight ? 0.0 : 2.0;
		PutGlove(At(6.0 + Press, G.HX + 1.5, G.HY - 2.0), At(0.2, -0.4, 1.0), Elbow);
	}
}

void ARocketFitView::DrawLeak(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FLeak& G = static_cast<const RYFit::FLeak&>(Game);
	static const TCHAR* const Foams[] = { TEXT("Foam_A"), TEXT("Foam_B"), TEXT("Foam_C") };
	Put(TEXT("OxyBoard"), FTransform::Identity);
	for (int32 I = 0; I < RYFit::FLeak::NumPoints * 2; ++I)
	{
		if (G.Foam[I])
		{
			double X, Y;
			RYFit::FLeak::FoamAt(I, X, Y);
			Put(Foams[I % 3], FTransform(Roll(I * 73.0), At(3.2, X, Y), FVector(0.75 + 0.25 * FMath::Sin(I * 2.1))));
		}
	}
	for (int32 I = 0; I < G.Num; ++I)
	{
		const FVector Where = At(3.6, G.LeakX[I], G.LeakY[I]);
		const double Round = (G.Done[I] - RYFit::FLeak::Found) / (1.0 - RYFit::FLeak::Found);
		if (Round > 0.01)
		{
			Put(TEXT("TapeWrap"), FTransform(FQuat::Identity, At(2.5, G.LeakX[I], G.LeakY[I]), FVector(0.85 + 0.15 * Round, 0.4 + 0.6 * Round, 0.85 + 0.15 * Round)));
		}
		if (G.Done[I] < 1 && G.Done[I] >= RYFit::FLeak::Found - 0.12)
		{
			// it blows bubbles; under the tape fewer and fewer
			for (int32 K = 0; K < 3; ++K)
			{
				const double Age = FMath::Frac(Clock * 1.3 + K / 3.0 + I * 0.17);
				const double Size = (0.35 + 1.1 * Age) * FMath::Lerp(1.0, 0.35, FMath::Clamp(Round, 0.0, 1.0));
				Put(TEXT("LeakBubble"), FTransform(Roll(Age * 60.0 + K * 120.0), Where + At(Age * 3.0, FMath::Sin(K * 2.0 + Clock) * 1.2, Age * 4.0), FVector(Size)));
			}
		}
	}
	if (!bHands || G.IsDone())
	{
		return;
	}
	if (G.bRight || G.At >= 0)
	{
		const FVector Roll3 = At(6.0, G.HX, G.HY);
		Put(TEXT("TapeRoll"), FTransform(Roll(-G.HY * 18.0), Roll3));
		PutGlove(Roll3 + At(1.6, 1.0, -1.2), At(1.0, 0.0, 0.0), Elbow);
	}
	else
	{
		const double Front = Slide(Eyes.Swing, G.bLeft ? 4.4 : 8.0, 20.f);
		Put(TEXT("Sponge"), FTransform(Roll(8.0 * FMath::Sin(Clock * 3.0)), At(Front, G.HX, G.HY)));
		PutGlove(At(Front + 3.0, G.HX, G.HY), At(0.0, 1.0, 0.2), Elbow);
	}
}

void ARocketFitView::DrawRoll(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FRoll& G = static_cast<const RYFit::FRoll&>(Game);
	const bool bDone = G.IsDone();
	const int32 I = FMath::Min(G.First(), G.Num - 1);
	Put(TEXT("RollBoard"), FTransform::Identity);
	constexpr double Radius = 6.5;
	auto Tank = [this](double X, double Turned)
	{
		// it lies on the curve, in a hollow on both of its sides: as high as the highest of what is under it lifts it
		double Up = -100.0;
		for (double Aside = -Radius + 0.25; Aside < Radius; Aside += 0.25)
		{
			Up = FMath::Max(Up, RYFit::FRoll::Height(X + Aside) + FMath::Sqrt(Radius * Radius - Aside * Aside));
		}
		const FVector Axis = At(4.0, X, Up);
		Put(TEXT("RollTank"), FTransform(Roll(-FMath::RadiansToDegrees(Turned)), Axis));
		return Axis;
	};
	const double Goal = G.Goal[I];
	if (bDone)
	{
		Put(TEXT("RollLatch"), FTransform(Tank(Goal, 0.0) - FVector(0.0, 0.0, 2.0)));
		return;
	}
	const FVector Axis = Tank(G.X, G.Turned);
	// the clamp stands open over the hollow it belongs to
	UStaticMeshComponent* Latch = Put(TEXT("RollLatch"), FTransform(FRotator(-55.0, 0.0, 0.0), At(9.0, Goal, RYFit::FRoll::Height(Goal) + 4.5)));
	if (bHands)
	{
		const bool bThere = FMath::Abs(G.X - Goal) <= RYFit::FRoll::Fit;
		Tint(Latch, bThere ? Green : Amber, bThere ? 1.f : 0.25f);
		const double Side = G.HX < G.X ? -1.0 : 1.0;
		const bool bOn = G.bLeft && G.bPushes;
		// he leans into it from the other side of where it shall go
		const FVector Palm = bOn ? Axis + At(4.5, -Side * 5.6, 0.5) : At(12.0, G.HX, G.HY);
		PutGlove(Palm, At(0.2, 0.0, 1.0), Side > 0 ? LeftElbow : Elbow, Side > 0);
	}
}

void ARocketFitView::DrawJacks(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FJacks& G = static_cast<const RYFit::FJacks&>(Game);
	constexpr double Ground = -19.0, Foot = 7.0, Ring = 13.0, Low = Ring - RYFit::FJacks::Rise - 1.5;
	Put(TEXT("EngineBoard"), FTransform::Identity);
	double Up[3];
	for (int32 I = 0; I < 3; ++I)
	{
		Up[I] = Slide(Eyes.Share[I], G.Raised(I), 20.f);
	}
	const double Tilt = FMath::RadiansToDegrees(FMath::Atan2(Up[2] - Up[0], 34.0));
	const double Middle = FMath::Max(Up[1], (Up[0] + Up[2]) * 0.5);
	const double Shake = G.Lean > RYFit::FJacks::Creaks && bHands ? 0.15 * FMath::Sin(Clock * 40.0) : 0.0;
	Put(TEXT("EngineBlock"), FTransform(Roll(Tilt * 1.6 + Shake), At(0.0, 0.0, Low + (Middle + (Up[0] + Up[2]) * 0.5) * 0.5 + 1.5)));
	for (int32 I = 0; I < 3; ++I)
	{
		const double Front = I == 1 ? 17.0 : 8.0, X = RYFit::FJacks::JackX(I);
		// the middle one stands before the bell and reaches less high in the picture
		const double Head = Low + Up[I] - 3.0;
		Put(TEXT("Jack"), FTransform(At(Front, X, Ground)));
		const double Rod = FMath::Max(1.0, Head - Ground - Foot);
		Put(TEXT("JackScrew"), FTransform(Roll(0.0) * FRotator(0.0, FMath::RadiansToDegrees(G.Angle[I]), 0.0).Quaternion(), At(Front, X, Ground + Foot), FVector(1.0, 1.0, Rod / 10.0)));
		UStaticMeshComponent* Top = Put(TEXT("JackHead"), FTransform(At(Front, X, Head)));
		const bool bHigh = bHands && G.Lean > RYFit::FJacks::Creaks && G.Raised(I) >= FMath::Max3(G.Raised(0), G.Raised(1), G.Raised(2)) - 0.01;
		if (bHigh)
		{
			Tint(Top, Red, 0.9f); // this one is ahead
		}
	}
	if (bHands && !G.IsDone())
	{
		const bool bOn = G.Held >= 0;
		const double Front = bOn && G.Held == 1 ? 20.0 : 12.0;
		PutGlove(At(Front, G.HX, G.HY), bOn ? At(1.0, 0.0, 0.0) : At(0.2, 0.2, 1.0), Elbow);
	}
}

void ARocketFitView::DrawTune(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FTune& G = static_cast<const RYFit::FTune&>(Game);
	const bool bDone = G.IsDone();
	const int32 R = FMath::Min(G.First(), G.Num - 1);
	const bool bFits = bDone || G.Matches(1.0);
	Put(TEXT("TvBoard"), FTransform::Identity);
	auto Wave = [this](const double* K, const FLinearColor& Color, float Glow, double Front)
	{
		constexpr int32 Bits = 34;
		constexpr double Wide = 38.0 / Bits;
		double Before = RYFit::FTune::Wave(K, -19.0);
		for (int32 I = 0; I < Bits; ++I)
		{
			const double X = -19.0 + (I + 1) * Wide;
			const double Now = RYFit::FTune::Wave(K, X);
			const FVector2D Way(Wide, Now - Before);
			Tint(Put(TEXT("TvTick"), FTransform(Roll(FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X))), At(Front, X - Wide * 0.5, 5.0 + (Now + Before) * 0.5), FVector(1.0, (Way.Size() + 0.25) / 0.7, 1.0))), Color, Glow);
			Before = Now;
		}
	};
	Wave(G.Goal[R], FLinearColor(0.9f, 0.32f, 0.03f), 0.7f, 0.6);
	Wave(bDone ? G.Goal[R] : G.Knob, bFits ? FLinearColor(0.4f, 1.f, 0.35f) : FLinearColor(0.1f, 0.75f, 0.45f), bFits ? 3.2f : 1.5f, 1.0);
	for (int32 K = 0; K < 3; ++K)
	{
		const bool bUsed = K < RYFit::FTune::KnobsOf(R);
		Slide(Eyes.Share[K], bUsed ? 1.0 : 0.0, 8.f);
		if (Eyes.Share[K] > 0.02f)
		{
			// a knob that is not wanted yet is not there: the seat is empty
			const FQuat Turn = Roll(135.0 - 270.0 * G.Knob[K]);
			Put(TEXT("TvKnob"), FTransform(Turn, At(FMath::Lerp(6.0, 1.0, static_cast<double>(Eyes.Share[K])), RYFit::FTune::KnobX(K), RYFit::FTune::KnobY), FVector(FMath::Max(0.05f, Eyes.Share[K]))));
		}
		const bool bLit = bDone || G.Done[K] >= 1;
		Tint(Put(TEXT("TvLamp"), FTransform(At(1.2, -6.0 + 6.0 * K, 18.5))), bLit ? Green : FLinearColor(0.05f, 0.03f, 0.02f), bLit ? 3.f : 0.05f);
	}
	if (bHands && !bDone)
	{
		PutGlove(At(G.Held >= 0 ? 5.0 : 9.0, G.HX, G.HY), G.Held >= 0 ? At(1.0, 0.0, 0.0) : At(0.2, 0.2, 1.0), Elbow);
	}
}

void ARocketFitView::DrawPuff(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	const RYFit::FPuff& G = static_cast<const RYFit::FPuff&>(Game);
	constexpr double Front = 5.0;
	Put(TEXT("PuffBoard"), FTransform::Identity);
	const float Full = FMath::Clamp(static_cast<float>(G.Steam / RYFit::FPuff::Full), 0.f, 1.f);
	const double Shake = G.Steam > 0 ? 0.8 * Full * FMath::Sin(Clock * 55.0) : 0.0;
	const FQuat Aim = Roll(FMath::RadiansToDegrees(G.Angle) + Shake);
	const FVector Pivot = At(Front, RYFit::FPuff::FromX, RYFit::FPuff::FromY);
	Put(TEXT("PuffNozzle"), FTransform(Aim, Pivot, FVector(1.0 + 0.06 * Full)));
	for (int32 I = 0; I < G.Num; ++I)
	{
		const bool bHit = G.Done[I] >= 1;
		const float Falls = Slide(Eyes.Share[I], bHit ? 1.0 : 0.0, 5.f);
		if (Falls > 0.97f)
		{
			continue;
		}
		const FQuat Hangs = Roll(FMath::RadiansToDegrees(G.Sway[I]) + Falls * 200.0);
		Put(TEXT("PuffCan"), FTransform(Hangs, At(Front - Falls * 2.0, RYFit::FPuff::CanX(I) + Falls * 5.0, RYFit::FPuff::Line - Falls * Falls * 40.0)));
	}
	for (const RYFit::FPuff::FRing& R : G.Rings)
	{
		if (R.Age >= 0)
		{
			const float Old = FMath::Clamp(static_cast<float>(R.Age) / 1.4f, 0.f, 1.f);
			const FQuat Way = Roll(FMath::RadiansToDegrees(FMath::Atan2(R.VY, R.VX)));
			Tint(Put(TEXT("PuffRing"), FTransform(Way, At(Front, R.X, R.Y), FVector(0.7 + 0.8 * Old))), FMath::Lerp(FLinearColor(0.85f, 0.85f, 0.8f), FLinearColor(0.3f, 0.3f, 0.3f), Old), 0.5f - 0.4f * Old);
		}
	}
	if (bHands && !G.IsDone())
	{
		PutGlove(Pivot + Aim.RotateVector(At(3.5, 3.0, -1.0)), Aim.RotateVector(At(0.0, 1.0, 0.2)), At(52.0, -6.0, -44.0));
	}
}

// ---------------------------------------------------------------------------------------------------------- what is heard and said

void ARocketFitView::KnockSound(int32 Kind, const FVector& Where, bool bNear)
{
	using namespace RocketFitView;
	const FVector Front = GetActorForwardVector();
	const float Pitch = FMath::FRandRange(0.94f, 1.06f), Loud = bNear ? 1.f : 0.75f;
	switch (Kind)
	{
	case RYFit::KnHammer:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Where, 0.8f * Loud, 1.35f * Pitch);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Where, 0.9f * Loud, 0.7f * Pitch);
		URYTactileFX::Burst(this, Where, Front, FRYBurstParams::Sparks(5));
		break;
	case RYFit::KnWood:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Where, 0.9f * Loud, 1.05f * Pitch);
		URYTactileFX::Burst(this, Where, Front, Grit(FLinearColor(0.42f, 0.28f, 0.14f), 5));
		break;
	case RYFit::KnClick: URYTactileFX::SoundThrottled(this, ClickSound, 0.05f, nullptr, ERYProcSfx::Click, Where, 0.45f * Loud, Pitch); break;
	case RYFit::KnRatchet: URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, Where, 0.5f * Loud, Pitch); break;
	case RYFit::KnHiss:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Hiss, Where, 0.6f * Loud, 1.15f * Pitch);
		URYTactileFX::Burst(this, Where, (Front + FVector::UpVector * 0.5f).GetSafeNormal(), Whiff(5));
		break;
	case RYFit::KnWet: URYTactileFX::SoundThrottled(this, WetSound, 0.12f, nullptr, ERYProcSfx::Splash, Where, 0.22f * Loud, 1.7f * Pitch); break;
	case RYFit::KnPop: URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Where, 0.8f * Loud, 1.6f * Pitch); break;
	case RYFit::KnThud: URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Where, 0.9f * Loud, 0.9f * Pitch); break;
	case RYFit::KnTin: URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Where, 0.6f * Loud, 0.55f * Pitch); break;
	case RYFit::KnSqueak: URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, Where, 0.35f * Loud, 0.55f * Pitch); break;
	default: // a mistake
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Where, 0.8f * Loud, 1.25f * Pitch);
		URYTactileFX::Burst(this, Where, Front, Grit(FLinearColor(0.35f, 0.3f, 0.26f), 6));
		break;
	}
}

void ARocketFitView::GameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const RYFit::FGame& Game, FString& OutNote, ERYTactileHudTone& OutTone)
{
	using namespace RocketFitView;
	const FVector Where = ToWorld(At(5.0, Event.B, Event.C));
	switch (Event.Id)
	{
	case RYFit::EvKnock:
		KnockSound(static_cast<int32>(Event.A), Where, true);
		if (Event.A == RYFit::KnHammer || Event.A == RYFit::KnWood || Event.A == RYFit::KnThud)
		{
			URYTactileFX::CameraKick(Prisoner, FVector(0.8f, 0.f, 0.f), FRotator(0.f, 0.f, -0.4f));
		}
		break;
	case RYFit::EvPiece:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, GetActorLocation(), 0.9f, 1.25f);
		if (!Game.IsDone())
		{
			OutNote = TEXT("Oldu, sıradaki!");
			OutTone = ERYTactileHudTone::Good;
		}
		break;
	case RYFit::EvSlip:
	{
		static const TCHAR* const Words[RYFit::NumGames][4] = {
			{ TEXT("Delikler üst üste değil!") },
			{ TEXT("Tam ortasına basma, kenarından it.") },
			{ TEXT("Fazla vurdun, kama fırladı!") },
			{ TEXT("Önce sacı çek."), TEXT("Sac daha kancaya gelmedi."), TEXT("Sacı kancanın altına hizala."), TEXT("Elinden kaçtı!") },
			{ TEXT("Kenara çarptı! Tam üstünde indir."), TEXT("Çok sallanıyor, önce durdur.") },
			{ TEXT("Dişler yuvaya denk değil, çevir.") },
			{ TEXT("Püskürdü! Boru yanlış dönük.") },
			{ TEXT("Burada kaçak yok.") },
			{ TEXT("Yeri burası değil."), TEXT("Daha yuvarlanıyor, dursun.") },
			{ TEXT("Motor kaydı! Üçünü eşit kaldır.") },
			{ TEXT("Olmadı.") },
			{ TEXT("Fazla sıkıştı, patladı!") } };
		KnockSound(RYFit::NumKnocks, Where, true);
		URYTactileFX::CameraKick(Prisoner, FVector(-1.3f, 0.3f, 0.f), FRotator(0.f, 0.f, 1.f));
		const TCHAR* Word = Words[FMath::Clamp(Game.Number - 1, 0, RYFit::NumGames - 1)][FMath::Clamp(static_cast<int32>(Event.A), 0, 3)];
		OutNote = Word ? Word : TEXT("");
		OutTone = ERYTactileHudTone::Bad;
		break;
	}
	case RYFit::EvDone:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, GetActorLocation(), 0.9f, 1.1f);
		OutNote = TEXT("Tamam, parça yerinde!");
		OutTone = ERYTactileHudTone::Good;
		break;
	default:
		break;
	}
}

void ARocketFitView::GamePulse(int32 Kind)
{
	KnockSound(Kind, ToWorld(RocketFitView::At(4.0, FMath::FRandRange(-16.0, 16.0), FMath::FRandRange(-8.0, 8.0))), false);
}

void ARocketFitView::GameHud(const RYFit::FGame& Game, FRYTactileHudState& Out, FString& OutStatus)
{
	auto Key = [&Out](const TCHAR* Cap, const TCHAR* Text, bool bNow = false) { Out.Controls.Emplace(FText::FromString(Cap), FText::FromString(Text), bNow); };
	auto Good = [&Out](bool bGood) { Out.StatusTone = bGood ? ERYTactileHudTone::Good : Out.StatusTone; };
	int Of = 0, Is = 0;
	Game.Tally(Of, Is);
	Out.TallyOf = Of;
	Out.TallyDone = Is;
	const bool bL = Game.bLeft;
	switch (Game.Number)
	{
	case 1:
	{
		const bool bFits = bL && FMath::Abs(static_cast<const RYFit::FSpring&>(Game).Rod) <= RYFit::FSpring::Fit;
		OutStatus = bFits ? TEXT("Delikler tuttu, çak!") : TEXT("Amortisörü yaya karşı it");
		Good(bFits);
		Key(TEXT("LMB"), TEXT("Basılı tut: kolu kavra"), !bL);
		Key(TEXT("Mouse"), TEXT("Yukarı it, delikleri üst üste tut"), bL && !bFits);
		Key(TEXT("RMB"), TEXT("Pimi çak"), bFits);
		break;
	}
	case 2:
		OutStatus = TEXT("Havayı açık kapaktan dışarı sür");
		Key(TEXT("LMB"), TEXT("Basılı tut: avucunla bastır"), !bL);
		Key(TEXT("Mouse"), TEXT("Kabarcığın arkasından it"), bL);
		break;
	case 3:
		OutStatus = TEXT("Eşiği çizgiye getir, kabarcık ortada dursun");
		Key(TEXT("LMB"), TEXT("Basılı tut, bırak: kamaya vur"), true);
		Key(TEXT("RMB"), TEXT("Kamayı biraz çek"));
		Key(TEXT("Mouse"), TEXT("Sol ya da sağ kama"));
		break;
	case 4:
	{
		const RYFit::FStretch& G = static_cast<const RYFit::FStretch&>(Game);
		const double Over = G.IsDone() ? 0.0 : G.Edge - RYFit::FStretch::RibAt(G.First());
		const bool bFits = bL && Over >= 0 && Over <= RYFit::FStretch::Window;
		OutStatus = bFits ? TEXT("Kancayı tak!") : TEXT("Sacı sıradaki kancaya kadar çek");
		Good(bFits);
		Key(TEXT("LMB"), TEXT("Basılı tut: sacı tut"), !bL);
		Key(TEXT("Mouse"), TEXT("Sağa çek"), bL && !bFits);
		Key(TEXT("RMB"), TEXT("Kancayı tak"), bFits);
		break;
	}
	case 5:
		OutStatus = TEXT("Halkayı alttakinin tam üstüne indir");
		Key(TEXT("Mouse"), TEXT("Salınımı karşıla"), !bL);
		Key(TEXT("LMB"), TEXT("Basılı tut: indir"), bL);
		Key(TEXT("RMB"), TEXT("Kaldır"));
		break;
	case 6:
	{
		const RYFit::FPorthole& G = static_cast<const RYFit::FPorthole&>(Game);
		const bool bFits = G.Held >= 0 && FMath::Abs(G.Angle[G.Held]) <= RYFit::FPorthole::Fit;
		OutStatus = bFits ? TEXT("Dişler yuvada, it!") : TEXT("Camı dişleri yuvaya gelene kadar çevir");
		Good(bFits);
		Key(TEXT("LMB"), TEXT("Basılı tut: camı tut"), G.Held < 0);
		Key(TEXT("Mouse"), TEXT("Çevir"), G.Held >= 0 && !bFits);
		Key(TEXT("RMB"), TEXT("Basılı tut: içeri it"), bFits);
		break;
	}
	case 7:
		OutStatus = TEXT("Vanadan motora yol yap");
		Key(TEXT("LMB"), TEXT("Boruyu çevir"));
		Key(TEXT("RMB"), TEXT("Ters çevir"));
		Key(TEXT("LMB"), TEXT("Soldaki vana: yakıtı aç"));
		break;
	case 8:
	{
		const RYFit::FLeak& G = static_cast<const RYFit::FLeak&>(Game);
		bool bOpen = false;
		for (int32 I = 0; I < G.Num; ++I)
		{
			bOpen |= G.Done[I] < 1 && G.Done[I] >= RYFit::FLeak::Found;
		}
		OutStatus = bOpen ? TEXT("Kaçak bulundu, bantla!") : TEXT("Boruyu köpükle, kaçağı bul");
		Key(TEXT("LMB"), TEXT("Basılı tut: köpük sür"), !bOpen);
		Key(TEXT("RMB"), TEXT("Kaçakta basılı tut, yukarı aşağı sar"), bOpen);
		break;
	}
	case 9:
	{
		const RYFit::FRoll& G = static_cast<const RYFit::FRoll&>(Game);
		const int32 I = FMath::Min(G.First(), G.Num - 1);
		const bool bThere = FMath::Abs(G.X - G.Goal[I]) <= RYFit::FRoll::Fit && FMath::Abs(G.VX) <= RYFit::FRoll::Slow;
		OutStatus = bThere ? TEXT("Yerinde, kilitle!") : TEXT("Tankı sallayıp tümsekten aşır");
		Good(bThere);
		Key(TEXT("LMB"), TEXT("Basılı tut: it"), !bL);
		Key(TEXT("Mouse"), TEXT("Sallandığı yöne it"), bL && !bThere);
		Key(TEXT("RMB"), TEXT("Kelepçeyi kapat"), bThere);
		break;
	}
	case 10:
	{
		const RYFit::FJacks& G = static_cast<const RYFit::FJacks&>(Game);
		const bool bLeans = G.Lean > RYFit::FJacks::Creaks;
		OutStatus = bLeans ? TEXT("Yana yatıyor! Öbür krikolara geç.") : TEXT("Motoru üç krikoyla eşit kaldır");
		Out.StatusTone = bLeans ? ERYTactileHudTone::Warn : Out.StatusTone;
		Key(TEXT("LMB"), TEXT("Basılı tut: kolu tut"), G.Held < 0);
		Key(TEXT("Mouse"), TEXT("Saat yönünde çevir"), G.Held >= 0);
		break;
	}
	case 11:
	{
		const RYFit::FTune& G = static_cast<const RYFit::FTune&>(Game);
		const bool bFits = G.Matches(1.0);
		OutStatus = bFits ? TEXT("Tuttu, bekle") : TEXT("Yeşil dalgayı turuncunun üstüne getir");
		Good(bFits);
		Key(TEXT("LMB"), TEXT("Basılı tut: düğmeyi tut"), G.Held < 0);
		Key(TEXT("Mouse"), TEXT("Çevir"), G.Held >= 0 && !bFits);
		break;
	}
	case 12:
		OutStatus = TEXT("Tenekeleri duman halkasıyla düşür");
		Key(TEXT("Mouse"), TEXT("Nişan al"));
		Key(TEXT("LMB"), TEXT("Basılı tut, bırak: üfle"), true);
		break;
	default:
		break;
	}
}
