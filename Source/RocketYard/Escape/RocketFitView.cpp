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
		TEXT("LegBoard"), TEXT("LegRod"), TEXT("LegSpring"), TEXT("LegPin"), TEXT("SeamBoard"), TEXT("SeamBead"), TEXT("SillBoard"), TEXT("SillBeam"),
		TEXT("LevelBubble"), TEXT("SillBolt"), TEXT("HullBoard"), TEXT("HullSheet"), TEXT("HullCurl"), TEXT("HullEdge"), TEXT("RivetHead"),
		TEXT("NoseBoard"), TEXT("NoseCone"), TEXT("NoseRope"), TEXT("NoseHook"), TEXT("NoseClamp"), TEXT("NoseLever"), TEXT("PortBoard"), TEXT("PortGlass"),
		TEXT("PipeBoard"), TEXT("PipeStraight"), TEXT("PipeElbow"), TEXT("PipeTee"), TEXT("PipeFuel_Straight"), TEXT("PipeFuel_Elbow"), TEXT("PipeFuel_Tee"),
		TEXT("OxyBoard"), TEXT("Sponge"), TEXT("Foam_A"), TEXT("Foam_B"), TEXT("Foam_C"), TEXT("LeakBubble"), TEXT("TapeRoll"), TEXT("TapeWrap"),
		TEXT("RollBoard"), TEXT("RollTank"), TEXT("RollLatch"), TEXT("HoseEnd"), TEXT("HoseBit"), TEXT("EngineBoard"), TEXT("EngineBlock"), TEXT("Jack"),
		TEXT("JackScrew"), TEXT("JackHead"), TEXT("TvBoard"), TEXT("TvKnob"), TEXT("TvTick"), TEXT("TvLamp"), TEXT("ChipBoard"), TEXT("Chip"),
		TEXT("SolderDot"), TEXT("TestBoard"), TEXT("PuffNozzle"), TEXT("TestFlame"), TEXT("TestNeedle"), TEXT("TestLever"), TEXT("PoleR"), TEXT("PoleB"),
		TEXT("PoleY"), TEXT("PlugR"), TEXT("PlugB"), TEXT("PlugY"), TEXT("LeadR"), TEXT("LeadB"), TEXT("LeadY"), TEXT("Hand"), TEXT("Sleeve"),
		TEXT("Hammer"), TEXT("Torch"), TEXT("Iron"), TEXT("RivetGun"), TEXT("Tweezers"), TEXT("Ratchet"), TEXT("Mark") };

	constexpr float SeenFrom = 2500.f; // cm
	/** Where the arms come from: out to the player, aside and below the picture (cm). The hand itself is always at what it holds */
	constexpr double ElbowFront = 27.0, ElbowAside = 17.0, ElbowUp = -48.0;
	/** The hammer: how long its face stays on what it struck (s) */
	constexpr double HammerRests = 0.06;
	const FLinearColor Green(0.08f, 0.8f, 0.16f), Amber(1.f, 0.45f, 0.06f), Red(0.9f, 0.05f, 0.02f), Fuel(1.f, 0.28f, 0.02f);

	/** Board space (cm): Right and Up as the player sees it, Front out of the board to him */
	FVector At(double Front, double Right, double Up) { return FVector(Front, -Right, Up); }
	/** Counterclockwise for the player */
	FQuat Roll(double Degrees) { return FRotator(0.0, 0.0, Degrees).Quaternion(); }
	/** Its face while it waits, at the lower right edge of the picture: nothing that is worked at lies there */
	const FVector HammerWaits = At(14.0, 24.5, -11.0);
	/** From a tool's tip to its grip, and from a plug to its tail (TOOL and PLUG of the Blender script) */
	const FVector ToolWay = At(0.48, 0.52, -0.71).GetSafeNormal(), PlugWay = At(0.55, -0.55, -0.63).GetSafeNormal();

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
	/** Small glowing bits that fall */
	FRYBurstParams Glints(int32 Count, float Speed)
	{
		FRYBurstParams P = FRYBurstParams::WeldSparks(Count);
		P.Speed = Speed; P.Gravity = 500.f; P.Life = 0.4f; P.SizeCm = 0.35f; P.EndSizeScale = 0.3f;
		return P;
	}
	/** A thin thread of smoke */
	FRYBurstParams Wisp(const FLinearColor& Color, int32 Count)
	{
		FRYBurstParams P = FRYBurstParams::Smoke(Color, Count);
		P.Speed = 22.f; P.Gravity = -30.f; P.Life = 0.9f; P.SizeCm = 0.5f; P.EndSizeScale = 2.6f;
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

	// What burns: the welding arc, the thruster's flame
	WorkGlow = CreateDefaultSubobject<UPointLightComponent>(TEXT("WorkGlow"));
	WorkGlow->SetupAttachment(RootComponent);
	WorkGlow->SetMobility(EComponentMobility::Movable);
	WorkGlow->SetIntensityUnits(ELightUnits::Candelas);
	WorkGlow->SetAttenuationRadius(70.f);
	WorkGlow->SetSpecularScale(0.4f);
	WorkGlow->SetCastShadows(false);
	WorkGlow->SetVisibility(false);

	for (const TCHAR* Name : RocketFitView::Models)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Finder(*FString::Printf(TEXT("/Game/Art/Rocket/Fit/SM_Fit_%s.SM_Fit_%s"), Name, Name));
		Pieces.Add(FName(Name)).Mesh = Finder.Object;
	}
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
	if (!Shown || Settles <= 0.f)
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
	const bool bTurnsOver = (Piece->GetRelativeScale3D().Y < 0.0) != (Where.GetScale3D().Y < 0.0);
	Piece->SetRelativeTransform(Where);
	if (bTurnsOver)
	{
		Piece->MarkRenderStateDirty(); // a right hand becomes a left one: its kept draw commands would show it inside out
	}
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

void ARocketFitView::PutHand(const FVector& Grip, const FVector& Thumb, bool bLeft)
{
	using namespace RocketFitView;
	// The hand's bar is its Z and its wrist lies at Wrist; the sleeve is a piece of its own, so that the arm can come from the edge whatever is held
	static const FVector Wrist(6.9, -5.9, -2.8);
	const float Side = bLeft ? -1.f : 1.f;
	const FVector Elbow = At(ElbowFront, -Grip.Y * 0.5 + ElbowAside * Side, ElbowUp);
	const FVector Up = Thumb.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector Arm = Elbow - Grip;
	const FQuat Turn = FRotationMatrix::MakeFromZX(Up, Arm - Up * (Arm | Up)).ToQuat() * FRotator(0.f, 44.f * Side, 0.f).Quaternion();
	const FTransform Hand(Turn, Grip, FVector(1.f, Side, 1.f));
	Put(TEXT("Hand"), Hand);
	const FVector From = Hand.TransformPosition(Wrist);
	Put(TEXT("Sleeve"), FTransform(FRotationMatrix::MakeFromXZ(Elbow - From, FVector::ForwardVector).ToQuat(), From, FVector(1.f, Side, 1.f)));
}

void ARocketFitView::PutHammer(const FVector& Contact, const FVector& Strike, const FVector& HandleTo, double Since)
{
	using namespace RocketFitView;
	// the model strikes along -X, its handle goes down to the player's right
	static const FVector Handle = At(0.30, 0.70, -0.65).GetSafeNormal();
	static const FVector Head(3.9, 0.0, 0.0);
	const FQuat Own = FRotationMatrix::MakeFromXZ(-FVector::ForwardVector, Handle).ToQuat().Inverse();
	const FTransform Struck(FRotationMatrix::MakeFromXZ(Strike, HandleTo).ToQuat() * Own, Contact);
	const FTransform Waits(FRotationMatrix::MakeFromXZ(At(-0.55, -0.75, 0.35), At(0.25, 0.55, -0.80)).ToQuat() * Own, HammerWaits);
	const double Away = Slide(Eyes.Swing, Since < HammerRests ? 0.0 : 1.0, Since < HammerRests ? 60.f : 17.f);
	FTransform Pose;
	Pose.Blend(Struck, Waits, Away);
	Pose.AddToTranslation(At(7.0 * FMath::Sin(UE_DOUBLE_PI * Away), 0.0, 0.0)); // over the things that stand out of the board
	Put(TEXT("Hammer"), Pose);
	PutHand(Pose.TransformPosition(Head + Handle * 15.0), Pose.GetRotation().RotateVector(-Handle));
}

void ARocketFitView::PutTool(const TCHAR* Mesh, const FVector& Tip)
{
	using namespace RocketFitView;
	Put(Mesh, FTransform(Tip));
	PutHand(Tip + ToolWay * 14.0, -ToolWay);
}

void ARocketFitView::PutMark(const FVector& Where, double Size, const FLinearColor& Color, bool bBeats)
{
	const float Beat = bBeats ? 0.5f + 0.5f * FMath::Sin(static_cast<float>(Clock) * 7.f) : 0.5f;
	Tint(Put(TEXT("Mark"), FTransform(FQuat::Identity, Where, FVector(Size * (1.0 + 0.08 * Beat)))), Color, 1.2f + 1.6f * Beat);
}

void ARocketFitView::PutLine(const TCHAR* Bit, const FVector& A, const FVector& B, const FVector& C, const FVector& D, int32 Count)
{
	FVector From = A;
	for (int32 I = 1; I <= Count; ++I)
	{
		const double T = static_cast<double>(I) / Count, S = 1.0 - T;
		const FVector To = A * (S * S * S) + B * (3.0 * S * S * T) + C * (3.0 * S * T * T) + D * (T * T * T);
		Put(Bit, FTransform(FRotationMatrix::MakeFromZ(To - From).ToQuat(), From, FVector(1.0, 1.0, FMath::Max(0.05, (To - From).Size()))));
		From = To;
	}
}

void ARocketFitView::Shine(const FVector& Where, const FLinearColor& Color, float Candelas)
{
	WorkGlow->SetRelativeLocation(Where);
	WorkGlow->SetLightColor(Color);
	WorkGlow->SetIntensity(Candelas);
	WorkGlow->SetVisibility(true);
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
	WorkGlow->SetVisibility(false);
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
	case 2: DrawSeam(Game, bHands); break;
	case 3: DrawSill(Game, bHands); break;
	case 4: DrawRivet(Game, bHands); break;
	case 5: DrawCone(Game, bHands); break;
	case 6: DrawPorthole(Game, bHands); break;
	case 7: DrawPipes(Game, bHands); break;
	case 8: DrawLeak(Game, bHands); break;
	case 9: DrawRoll(Game, bHands); break;
	case 10: DrawJacks(Game, bHands); break;
	case 11: DrawTune(Game, bHands); break;
	case 12: DrawIgnite(Game, bHands); break;
	default: break;
	}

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
	// the pin's tip: outside, then half its way deeper with every blow
	const double Tip = FMath::Lerp(5.4, -2.6, static_cast<double>(Slide(Eyes.Share[I], bDone ? 1.0 : G.Done[I], 30.f)));
	const bool bFits = FMath::Abs(Rod) <= RYFit::FSpring::Fit;
	UStaticMeshComponent* Pin = Put(TEXT("LegPin"), FTransform(At(Tip, 0.0, 0.0)));
	if (bHands && !bDone && bFits)
	{
		Tint(Pin, Green, 0.6f); // now
	}
	if (!bHands)
	{
		return;
	}
	// the last blow is seen, too: the rules stand still by then
	PutHammer(At(Tip + 9.4, 0.0, 0.0), At(-1.0, 0.0, 0.0), At(0.3, 0.7, -0.65), G.Swing + G.DoneT);
	if (bDone)
	{
		return;
	}
	if (G.bLeft)
	{
		PutHand(At(4.2, 0.0, Rod - 24.3), At(0.0, 1.0, 0.0), true);
	}
	else
	{
		PutHand(At(9.0, G.HX * 0.3 - 6.0, -17.0 + G.HY * 0.2), At(0.0, 1.0, 0.0), true);
	}
}

void ARocketFitView::DrawSeam(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	using FSeam = RYFit::FSeam;
	const FSeam& G = static_cast<const FSeam&>(Game);
	Put(TEXT("SeamBoard"), FTransform::Identity);
	for (int32 I = 0; I < FSeam::Cells; ++I)
	{
		if (G.Fill[I] < 0.12)
		{
			continue;
		}
		const double X = FSeam::CellX(I), Slope = FSeam::JointY(X + 0.5) - FSeam::JointY(X - 0.5);
		const double Size = 0.55 + 0.45 * G.Fill[I];
		UStaticMeshComponent* Bead = Put(TEXT("SeamBead"), FTransform(Roll(FMath::RadiansToDegrees(FMath::Atan(Slope))), At(0.4, X, FSeam::JointY(X)), FVector(Size)));
		// white hot under the torch, then orange, then dark red, then it is steel again
		const double Heat = G.Fill[I] < 1 ? 1.0 : FMath::Exp(-G.Age[I] * 0.9);
		if (Heat > 0.05)
		{
			Tint(Bead, FMath::Lerp(FLinearColor(0.22f, 0.05f, 0.02f), FLinearColor(1.f, 0.42f, 0.08f), static_cast<float>(FMath::Sqrt(Heat))), 0.15f + 6.f * static_cast<float>(Heat * Heat));
		}
	}
	if (!bHands || G.IsDone())
	{
		return;
	}
	const int32 Gap = G.Gap();
	const double GapX = FSeam::CellX(FMath::Min(Gap, FSeam::Cells - 1));
	if (!G.bArc || FMath::Abs(GapX - G.HX) > 4.0)
	{
		PutMark(At(1.0, GapX, FSeam::JointY(GapX)), 0.8, Green); // here it goes on
	}
	const FVector Tip = At(Slide(Eyes.Swing, G.bLeft ? 0.9 : 3.5, 20.f), G.HX, G.HY);
	PutTool(TEXT("Torch"), Tip);
	if (G.bArc)
	{
		const float Flicker = FMath::FRandRange(0.7f, 1.f);
		Tint(Put(TEXT("SolderDot"), FTransform(FQuat::Identity, Tip - FVector(0.5, 0.0, 0.0), FVector(0.6 + 0.3 * Flicker))), FLinearColor(0.65f, 0.85f, 1.f), 22.f * Flicker);
		Shine(Tip + FVector(9.0, 0.0, 0.0), FLinearColor(0.6f, 0.8f, 1.f), 0.55f * Flicker);
	}
}

void ARocketFitView::DrawSill(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	using FSill = RYFit::FSill;
	const FSill& G = static_cast<const FSill&>(Game);
	const bool bLevel = G.Done[0] >= 1;
	const double Side = G.Loose == 0 ? -1.0 : 1.0;
	const double End = Slide(Eyes.Aside[0], bLevel ? 0.0 : G.End, 30.f);
	Put(TEXT("SillBoard"), FTransform::Identity);
	const FTransform Beam(Roll(Side * FMath::RadiansToDegrees(FMath::Atan2(End, 2.0 * FSill::BoltX))), At(4.0, 0.0, FSill::Mark + End * 0.5));
	Put(TEXT("SillBeam"), Beam);
	UStaticMeshComponent* Bubble = Put(TEXT("LevelBubble"), FTransform(Beam.GetRotation(), Beam.TransformPosition(At(4.95, FMath::Clamp(Side * End * 1.1, -6.5, 6.5), 0.35))));
	if (bLevel || FMath::Abs(G.End) <= FSill::Fit * 1.3)
	{
		Tint(Bubble, FLinearColor(0.75f, 1.f, 0.55f), 1.4f);
	}
	constexpr double Face = 2.7; // of the beam before its middle
	FVector Bolt[2];
	for (int32 I = 0; I < 2; ++I)
	{
		// the beam hangs on the one; the other goes in when it is level
		const bool bThere = bLevel || I != G.Loose;
		const float Far = Slide(Eyes.Share[I], bThere ? 0.0 : 1.0, 7.f);
		const double Out = 2.6 * (1.0 - G.Done[1 + I]) + 14.0 * Far;
		Bolt[I] = Beam.TransformPosition(At(Face + Out, FSill::SideX(I), 0.0));
		if (bThere)
		{
			Put(TEXT("SillBolt"), FTransform(Beam.GetRotation() * Roll(-360.0 * FSill::Turns * G.Done[1 + I]), Bolt[I]));
		}
	}
	if (!bHands || G.IsDone())
	{
		return;
	}
	if (!bLevel)
	{
		const double Off = Slide(Eyes.Swing, G.bLeft ? 0.0 : 1.0, 14.f);
		PutHand(Beam.TransformPosition(At(3.4 + 4.0 * Off, Side * 21.8, -1.6 - 3.0 * Off)), Beam.TransformVector(At(0.0, 1.0, 0.0)), Side < 0);
		return;
	}
	int32 I = G.Held >= 0 ? G.Held : G.HX < 0 ? 0 : 1;
	I = G.Done[1 + I] >= 1 ? 1 - I : I;
	const FVector2D Arm(G.HX - FSill::SideX(I), G.HY - FSill::Mark);
	const float Want = static_cast<float>(G.Held >= 0 ? FMath::RadiansToDegrees(FMath::Atan2(Arm.Y, Arm.X)) : 60.0);
	Eyes.Share[4 + I] = bFresh ? Want : FMath::FixedTurn(Eyes.Share[4 + I], Want, 900.f * Step);
	const double A = FMath::DegreesToRadians(Eyes.Share[4 + I]);
	const FVector Handle = At(0.06, FMath::Cos(A), FMath::Sin(A));
	Put(TEXT("Ratchet"), FTransform(Roll(Eyes.Share[4 + I] - 90.0), Bolt[I] + At(0.5, 0.0, 0.0)));
	PutHand(Bolt[I] + At(3.6, 0.0, 0.0) + Handle * 14.0, -Handle, I == 0);
	if (G.Held < 0)
	{
		PutMark(Bolt[I] + At(2.2, 0.0, 0.0), 1.15, Green);
	}
}

void ARocketFitView::DrawRivet(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	using FRivet = RYFit::FRivet;
	const FRivet& G = static_cast<const FRivet&>(Game);
	const bool bShut = G.Done[0] >= 1;
	Put(TEXT("HullBoard"), FTransform::Identity);
	const double Edge = bShut ? FRivet::HoleX - 1.6 : G.Edge;
	Put(TEXT("HullSheet"), FTransform(FQuat::Identity, At(2.5, FRivet::From, 0.0), FVector(1.0, FMath::Max(0.05, (Edge - FRivet::From) / 10.0), 1.0)));
	// the roll gets thinner the more of it lies on the ribs
	const double Thick = FMath::Lerp(1.0, 0.45, FMath::Clamp((G.Edge - FRivet::From) / (FRivet::Shut - FRivet::From), 0.0, 1.0));
	const FVector Curl = At(2.5 + 2.0 * Thick, Edge + 2.0 * Thick, 0.0);
	if (!bShut)
	{
		Put(TEXT("HullCurl"), FTransform(Roll(0.0), Curl, FVector(Thick, Thick, 1.0)));
	}
	else
	{
		Put(TEXT("HullEdge"), FTransform(At(2.5, FRivet::HoleX, 0.0)));
	}
	int32 Next = INDEX_NONE;
	for (int32 I = 0; I < 4; ++I)
	{
		const FVector Hole = At(3.72, FRivet::HoleX, FRivet::HoleY(I));
		const bool bIn = G.Done[1 + I] >= 1;
		const float Cool = Slide(Eyes.Share[I], bIn ? 0.0 : 1.0, 5.f);
		if (bIn)
		{
			UStaticMeshComponent* Head = Put(TEXT("RivetHead"), FTransform(FQuat::Identity, Hole, FVector(1.0 + 0.5 * FMath::Max(0.f, Cool - 0.6f))));
			if (Cool > 0.08f)
			{
				Tint(Head, FLinearColor(1.f, 0.4f, 0.08f), 5.f * Cool * Cool);
			}
		}
		else if (Next == INDEX_NONE)
		{
			Next = I;
		}
	}
	if (!bHands || G.DoneT > 0.25)
	{
		return;
	}
	if (!bShut)
	{
		PutHand(Curl + At((G.bLeft ? 5.4 : 8.5) * Thick, 0.0, 0.0), At(0.0, 0.0, 1.0), true);
		return;
	}
	if (Next != INDEX_NONE)
	{
		PutMark(At(4.4, FRivet::HoleX, FRivet::HoleY(Next)), 0.85, Green);
	}
	const double Off = Slide(Eyes.Swing, G.Jab + G.DoneT < 0.09 ? 0.0 : 1.0, G.Jab + G.DoneT < 0.09 ? 60.f : 16.f);
	PutTool(TEXT("RivetGun"), At(4.4 + 3.6 * Off, G.HX, G.HY));
}

void ARocketFitView::DrawCone(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	using FCone = RYFit::FCone;
	const FCone& G = static_cast<const FCone&>(Game);
	const bool bSits = G.Done[0] >= 1;
	Put(TEXT("NoseBoard"), FTransform::Identity);
	const FVector Load = At(0.0, G.X, G.Y), Over = At(0.0, G.Hook, 32.0);
	const FVector Hang = Load + FVector(0.0, 0.0, FCone::High + 1.0);
	const FQuat Lean = Roll(bSits ? 0.0 : FMath::RadiansToDegrees(FMath::Atan2(G.X - G.Hook, 30.0)) * 0.7);
	Put(TEXT("NoseCone"), FTransform(Lean, Load));
	Put(TEXT("NoseHook"), FTransform(Lean, Hang));
	Put(TEXT("NoseRope"), FTransform(FRotationMatrix::MakeFromZX(Over - Hang, FVector::ForwardVector).ToQuat(), Hang + (Over - Hang).GetSafeNormal() * 7.4, FVector(1.0, 1.0, FMath::Max(0.1, ((Over - Hang).Size() - 7.0) / 10.0))));
	// the clamp waits round the frame, comes up to the joint and its lever falls shut
	const float Shut = Slide(Eyes.Share[0], G.Closes, 40.f);
	const double Up = FCone::Bottom - 4.2 * (1.0 - FMath::Min(1.0, Shut * 1.7));
	const FQuat Lever = FRotator(0.0, 80.0 * (1.0 - FMath::Clamp(Shut * 2.4 - 1.4, 0.0, 1.0)), 0.0).Quaternion() * FQuat::Identity;
	const FVector Pin = At(9.3, 3.4, Up);
	UStaticMeshComponent* Band = Put(TEXT("NoseClamp"), FTransform(At(0.0, 0.0, Up)));
	Put(TEXT("NoseLever"), FTransform(Lever.Inverse(), Pin));
	if (!bHands || G.IsDone())
	{
		return;
	}
	if (bSits)
	{
		if (Shut < 0.1f)
		{
			Tint(Band, Green, 0.35f + 0.25f * FMath::Sin(static_cast<float>(Clock) * 7.f));
		}
		PutHand(Pin + Lever.Inverse().RotateVector(At(1.2, -9.6, 0.0)), Lever.Inverse().RotateVector(At(0.0, 1.0, 0.0)));
		return;
	}
	// he holds the rope's other end, beside the work
	for (int32 K = 0; K < 5; ++K)
	{
		Put(TEXT("NoseRope"), FTransform(At(12.0, 25.0, -24.0 + K * 10.0)));
	}
	const double Pull = FMath::Fmod(G.Y * 0.8 + 100.0, 4.0);
	PutHand(At(12.0, 25.0, -8.0 + Pull), FVector::UpVector);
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
			PutHand(At(Now + 2.8, RYFit::FPorthole::SeatX(K) + Shake, 0.0), Turn.RotateVector(At(0.0, 1.0, 0.0)));
		}
	}
	if (bHands && G.Held < 0 && !G.IsDone())
	{
		PutHand(At(9.0, G.HX, G.HY), At(0.0, 0.3, 1.0));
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
		PutHand(At(6.0 + Press, G.HX + 1.5, G.HY - 2.0), At(0.2, -0.4, 1.0));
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
		PutHand(Roll3 + At(1.6, 1.0, -1.2), At(1.0, 0.0, 0.0));
	}
	else
	{
		const double Front = Slide(Eyes.Swing, G.bLeft ? 4.4 : 8.0, 20.f);
		Put(TEXT("Sponge"), FTransform(Roll(8.0 * FMath::Sin(Clock * 3.0)), At(Front, G.HX, G.HY)));
		PutHand(At(Front + 3.0, G.HX, G.HY), At(0.0, 1.0, 0.2));
	}
}

void ARocketFitView::DrawRoll(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	using FRoll = RYFit::FRoll;
	const FRoll& G = static_cast<const FRoll&>(Game);
	const bool bLies = G.Done[0] >= 1, bStrapped = G.Done[1] >= 1;
	Put(TEXT("RollBoard"), FTransform::Identity);
	// it lies on the curve, in a hollow on both of its sides: as high as the highest of what is under it lifts it
	double Up = -100.0;
	for (double Aside = -FRoll::Radius + 0.25; Aside < FRoll::Radius; Aside += 0.25)
	{
		Up = FMath::Max(Up, FRoll::Height(G.X + Aside) + FMath::Sqrt(FMath::Square(FRoll::Radius) - Aside * Aside));
	}
	const FVector Axis = At(4.0, G.X, Up);
	Put(TEXT("RollTank"), FTransform(Roll(-FMath::RadiansToDegrees((G.X - G.Goal) / FRoll::Radius)), Axis));
	// the strap is hinged at the bed and leans back against the hull until it is thrown over the tank
	const float Shut = Slide(Eyes.Share[0], G.Closes, 40.f);
	const FQuat Tilt = FRotator(64.0 * (1.0 - Shut), 0.0, 0.0).Quaternion();
	const FTransform Bed(Tilt, At(4.0, G.Goal, FRoll::Axis - 2.0));
	UStaticMeshComponent* Strap = Put(TEXT("RollLatch"), Bed);
	// the hose hangs from above
	const bool bPlugged = G.Done[2] >= 1;
	const FVector Hose = At(Slide(Eyes.Aside[1], bPlugged ? 7.2 : G.bHose ? 9.5 : 8.0, 16.f), G.HoseX, G.HoseY);
	Put(TEXT("HoseEnd"), FTransform(Hose));
	const FVector Neck = Hose + At(4.2, 0.0, 3.3);
	PutLine(TEXT("HoseBit"), Neck, Neck + At(0.0, 0.0, 7.0), At(7.0, G.RestX(), 15.0), At(5.0, G.RestX(), 27.0), 18);
	if (!bHands || G.IsDone())
	{
		return;
	}
	const bool bLeftHand = G.Goal > 0;
	if (!bLies)
	{
		const double Side = G.HX < G.X ? -1.0 : 1.0;
		// he leans into it from the other side of where it shall go
		const FVector Palm = G.bLeft && G.bPushes ? Axis + At(4.5, -Side * 6.2, 0.5) : At(12.0, G.HX, G.HY);
		PutHand(Palm, At(0.2, 0.0, 1.0), Side > 0);
	}
	else if (!bStrapped)
	{
		if (Shut < 0.1f)
		{
			Tint(Strap, Green, 0.5f + 0.3f * FMath::Sin(static_cast<float>(Clock) * 7.f));
		}
		PutHand(Bed.TransformPosition(At(5.5, bLeftHand ? -5.0 : 5.0, 8.6)), At(0.0, 1.0, 0.0), bLeftHand);
	}
	else
	{
		if (G.bHose)
		{
			PutMark(At(8.2, G.PlugX(), FRoll::PlugY), 0.95, Green);
		}
		else
		{
			PutMark(Hose + At(0.6, 0.0, 0.0), 1.05, Green);
		}
		PutHand(G.bHose ? Neck + At(0.0, 0.0, 2.5) : At(14.0, G.HX, G.HY), At(0.0, 0.1, 1.0), bLeftHand);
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
		// the crank goes round with the mouse: up on the screen is away from him
		const bool bHis = bHands && G.Held == I;
		if (bHis)
		{
			const float Want = static_cast<float>(-FMath::RadiansToDegrees(FMath::Atan2(G.HY - RYFit::FJacks::CrankY, G.HX - X)) - 33.7);
			Eyes.Share[4 + I] = bFresh ? Want : FMath::FixedTurn(Eyes.Share[4 + I], Want, 900.f * Step);
		}
		const FTransform Crank(FRotator(0.0, Eyes.Share[4 + I], 0.0), At(Front, X, Head));
		UStaticMeshComponent* Top = Put(TEXT("JackHead"), Crank);
		if (bHis)
		{
			PutHand(Crank.TransformPosition(At(5.0, 7.6, 0.4)), At(0.0, 0.0, 1.0));
		}
		const bool bHigh = bHands && G.Lean > RYFit::FJacks::Creaks && G.Raised(I) >= FMath::Max3(G.Raised(0), G.Raised(1), G.Raised(2)) - 0.01;
		if (bHigh)
		{
			Tint(Top, Red, 0.9f); // this one is ahead
		}
	}
	if (bHands && !G.IsDone() && G.Held < 0)
	{
		PutHand(At(24.0, G.HX, G.HY), At(0.2, 0.2, 1.0));
	}
}

void ARocketFitView::DrawTune(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	using FTune = RYFit::FTune;
	const FTune& G = static_cast<const FTune&>(Game);
	const bool bDone = G.IsDone(), bSoldered = G.IsSoldered(), bIn = G.Done[0] >= 1;
	const bool bFits = bDone || G.Matches(1.0);
	Put(TEXT("TvBoard"), FTransform::Identity);
	const double On = G.On;
	auto Wave = [this, On](const double* K, const FLinearColor& Color, float Glow, double Front)
	{
		constexpr int32 Bits = 34;
		constexpr double Wide = 38.0 / Bits;
		double Before = On * FTune::Wave(K, -19.0);
		for (int32 I = 0; I < Bits; ++I)
		{
			const double X = -19.0 + (I + 1) * Wide;
			const double Now = On * FTune::Wave(K, X);
			const FVector2D Way(Wide, Now - Before);
			Tint(Put(TEXT("TvTick"), FTransform(Roll(FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X))), At(Front, X - Wide * 0.5, 5.0 + (Now + Before) * 0.5), FVector(1.0, (Way.Size() + 0.25) / 0.7, 1.0))), Color, Glow);
			Before = Now;
		}
	};
	if (On > 0.03)
	{
		const float Warm = static_cast<float>(On);
		Wave(G.Goal, FLinearColor(0.9f, 0.32f, 0.03f), 0.7f * Warm, 0.6);
		Wave(bDone ? G.Goal : G.Knob, bFits ? FLinearColor(0.4f, 1.f, 0.35f) : FLinearColor(0.1f, 0.75f, 0.45f), (bFits ? 3.2f : 1.5f) * Warm, 1.0);
	}
	for (int32 K = 0; K < 3; ++K)
	{
		Put(TEXT("TvKnob"), FTransform(Roll(135.0 - 270.0 * G.Knob[K]), At(1.0, FTune::KnobX(K), FTune::KnobY)));
		const bool bLit = K == 0 ? bIn : K == 1 ? bSoldered : bDone;
		Tint(Put(TEXT("TvLamp"), FTransform(At(1.2, -6.0 + 6.0 * K, 18.5))), bLit ? Green : FLinearColor(0.05f, 0.03f, 0.02f), bLit ? 3.f : 0.05f);
	}
	// the drawer with the chip's board: it is pushed in to the left when all is soldered
	const float Away = Slide(Eyes.Aside[0], bSoldered ? 1.0 : 0.0, 5.f);
	if (Away < 0.95f)
	{
		const double Aside = -76.0 * Away;
		Put(TEXT("ChipBoard"), FTransform(At(6.0, Aside, 0.0)));
		const FVector Chip = bIn ? At(6.7, Aside, FTune::SocketY) : At(11.0 + 1.5 * FMath::Sin(FMath::Min(1.0, G.Lifts * 2.0) * UE_DOUBLE_PI), G.ChipX, G.ChipY);
		Put(TEXT("Chip"), FTransform(Roll(bIn ? 0.0 : 4.0 * FMath::Sin(G.Lifts * 40.0) * G.Lifts), Chip));
		const int32 At0 = bIn && G.bLeft ? G.PadAt() : INDEX_NONE;
		const bool bOver = !bIn && FVector2D(G.ChipX, G.ChipY - FTune::SocketY).Size() <= FTune::ChipFit;
		int32 Next = INDEX_NONE;
		for (int32 I = 0; I < FTune::Pads; ++I)
		{
			const FVector Pad = At(6.5, Aside + FTune::PadX(I), FTune::PadY(I));
			const double Is = G.Done[1 + I];
			const float Hot = Slide(Eyes.Share[I], At0 == I ? 1.0 : 0.0, At0 == I ? 12.f : 1.6f);
			if (Is > 0.02)
			{
				UStaticMeshComponent* Dot = Put(TEXT("SolderDot"), FTransform(FQuat::Identity, Pad, FVector(FMath::Pow(Is, 0.4))));
				if (Hot > 0.05f)
				{
					Tint(Dot, FLinearColor(1.f, 0.5f, 0.15f), 0.2f + 3.f * Hot * Hot);
				}
			}
			Next = Is < 1 && Next == INDEX_NONE ? I : Next;
			if (bHands && !bIn)
			{
				PutMark(Pad + At(0.2, 0.0, 0.0), 0.8, bOver ? Green : Amber, false); // here its four long legs have to come to lie
			}
		}
		if (bHands && bIn && !bSoldered && At0 == INDEX_NONE && Next != INDEX_NONE)
		{
			PutMark(At(7.2, FTune::PadX(Next), FTune::PadY(Next)), 0.9, Green);
		}
		if (bHands && !bIn)
		{
			PutTool(TEXT("Tweezers"), Chip + At(1.4, 5.8, -1.6));
		}
		else if (bHands && !bSoldered)
		{
			PutTool(TEXT("Iron"), At(Slide(Eyes.Swing, G.bLeft ? 7.7 : 10.5, 20.f), G.HX, G.HY));
		}
	}
	if (bHands && bSoldered && !bDone && On >= 1)
	{
		PutHand(At(G.Held >= 0 ? 5.0 : 9.0, G.HX, G.HY), G.Held >= 0 ? At(1.0, 0.0, 0.0) : At(0.2, 0.2, 1.0));
	}
}

void ARocketFitView::DrawIgnite(const RYFit::FGame& Game, bool bHands)
{
	using namespace RocketFitView;
	using FIgnite = RYFit::FIgnite;
	const FIgnite& G = static_cast<const FIgnite&>(Game);
	static const TCHAR* const Poles[] = { TEXT("PoleR"), TEXT("PoleB"), TEXT("PoleY") };
	static const TCHAR* const Plugs[] = { TEXT("PlugR"), TEXT("PlugB"), TEXT("PlugY") };
	static const TCHAR* const Bits[] = { TEXT("LeadR"), TEXT("LeadB"), TEXT("LeadY") };
	const bool bDone = G.IsDone(), bPlugged = G.IsPlugged();
	Put(TEXT("TestBoard"), FTransform::Identity);
	int32 Next = INDEX_NONE;
	for (int32 I = 0; I < FIgnite::Leads; ++I)
	{
		const bool bIn = G.Done[I] >= 1;
		Next = !bIn && Next == INDEX_NONE ? I : Next;
		Put(Poles[I], FTransform(At(1.1, FIgnite::PoleX, FIgnite::RowY(G.Pole[I]))));
		const FVector Plug = At(Slide(Eyes.Share[I], bIn ? 1.9 : G.Held == I ? 5.0 : 3.0, 22.f), G.PlugX[I], G.PlugY[I]);
		Put(Plugs[I], FTransform(Plug));
		const FVector Tail = Plug + At(1.1, 0.0, 0.0) + PlugWay * 7.2, Box = At(-0.4, -24.8, FIgnite::RowY(I) - 3.0);
		PutLine(Bits[I], Box, Box + At(2.0, 7.0, -1.0), Tail + PlugWay * 6.0, Tail, 16);
	}
	// the thruster: the more pressure the longer its flame
	const float Fire = G.bOn ? static_cast<float>(G.Gauge) : 0.f;
	Put(TEXT("PuffNozzle"), FTransform(Roll(Fire * 0.8 * FMath::Sin(Clock * 55.0)), At(5.0, -24.0, -13.0)));
	const float Burns = Slide(Eyes.Aside[0], bDone ? 0.7 : Fire, 18.f);
	if (Burns > 0.06f)
	{
		const bool bRed = Burns > FIgnite::GreenTo;
		const double Flick = 1.0 + 0.10 * FMath::Sin(Clock * 47.0) + 0.06 * FMath::Sin(Clock * 83.0);
		const FVector Mouth = At(5.0, -12.0, -13.0);
		Tint(Put(TEXT("TestFlame"), FTransform(FQuat::Identity, Mouth, FVector(0.55 + 0.5 * Burns, (0.35 + 1.9 * Burns) * Flick, 0.55 + 0.5 * Burns))), bRed ? FLinearColor(1.f, 0.10f, 0.02f) : FLinearColor(1.f, 0.30f, 0.03f), 4.f);
		Tint(Put(TEXT("TestFlame"), FTransform(FQuat::Identity, Mouth + At(1.6, 0.0, 0.0), FVector(0.35 + 0.35 * Burns, (0.25 + 1.1 * Burns) * Flick, 0.35 + 0.35 * Burns))), FLinearColor(1.f, 0.75f, 0.25f), 9.f);
		Shine(Mouth + At(8.0, 6.0, 0.0), FLinearColor(1.f, 0.5f, 0.15f), static_cast<float>(1.2 * Burns * Flick));
	}
	const double Shake = G.Gauge > FIgnite::GreenTo ? 2.0 * FMath::Sin(Clock * 60.0) : 0.0;
	Put(TEXT("TestNeedle"), FTransform(Roll(215.0 - 250.0 * Slide(Eyes.Aside[1], bDone ? 0.67 : G.Gauge, 25.f) + Shake), At(0.55, 20.5, 7.5)));
	const double Tip = Slide(Eyes.Aside[2], G.bOn || bDone ? 34.0 : -34.0, 22.f);
	const FVector Pin = At(1.9, FIgnite::LeverX, FIgnite::LeverY);
	const FQuat Lever = FRotator(Tip, 0.0, 0.0).Quaternion();
	Put(TEXT("TestLever"), FTransform(Lever, Pin));
	const bool bLit = G.bOn || bDone;
	const float Blink = 0.5f + 0.5f * FMath::Sin(static_cast<float>(Clock) * 7.f);
	Tint(Put(TEXT("TvLamp"), FTransform(At(1.5, FIgnite::LeverX - 8.4, FIgnite::LeverY + 2.4))), bLit ? Green : bPlugged ? Amber : FLinearColor(0.05f, 0.03f, 0.02f), bLit ? 3.f : bPlugged ? 3.f * Blink : 0.05f);
	if (!bHands || bDone)
	{
		return;
	}
	if (!bPlugged)
	{
		if (G.Held >= 0)
		{
			PutMark(At(2.6, FIgnite::PoleX, FIgnite::RowY(G.Pole[G.Held])), 1.1, Green);
			PutHand(At(Eyes.Share[G.Held] + 1.1, G.PlugX[G.Held], G.PlugY[G.Held]) + PlugWay * 5.2, -PlugWay, true);
		}
		else
		{
			PutMark(At(4.6, G.PlugX[Next], G.PlugY[Next]), 0.85, Green);
			PutHand(At(11.0, G.HX, G.HY) + PlugWay * 3.0, -PlugWay, true);
		}
		return;
	}
	if (!G.bOn)
	{
		PutMark(Pin + At(3.0, 0.0, 0.0), 1.7, Green);
		PutHand(At(12.0, G.HX, G.HY), At(0.2, -0.3, 1.0));
		return;
	}
	PutHand(Pin + Lever.RotateVector(At(6.0, 0.6, -0.6)), At(0.1, 1.0, 0.1));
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
		URYTactileFX::Burst(this, Where, Front, Glints(7, 190.f)); // no flash of light: so close it would hide everything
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
	case RYFit::KnWeld:
		URYTactileFX::SoundThrottled(this, ArcSound, 0.16f, nullptr, ERYProcSfx::Arc, Where, 0.45f * Loud, Pitch);
		URYTactileFX::Burst(this, Where, Front, Glints(4, 150.f));
		break;
	case RYFit::KnSolder:
		URYTactileFX::SoundThrottled(this, ArcSound, 0.3f, nullptr, ERYProcSfx::Sizzle, Where, 0.5f * Loud, 1.3f * Pitch);
		URYTactileFX::Burst(this, Where, FVector::UpVector, Wisp(FLinearColor(0.75f, 0.77f, 0.8f), 2));
		break;
	case RYFit::KnFlame:
		URYTactileFX::SoundThrottled(this, ArcSound, 0.2f, nullptr, ERYProcSfx::Hiss, Where, 0.5f * Loud, 0.55f * Pitch);
		URYTactileFX::Burst(this, Where, -GetActorRightVector(), Wisp(FLinearColor(0.2f, 0.2f, 0.2f), 2));
		break;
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
		if (Game.Number == 2)
		{
			break; // the seam is one piece of work, however it is kept
		}
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, GetActorLocation(), 0.9f, 1.25f);
		if (!Game.IsDone() && Game.Number != 4)
		{
			OutNote = TEXT("Oldu, sıradaki!");
			OutTone = ERYTactileHudTone::Good;
		}
		break;
	case RYFit::EvSlip:
	{
		static const TCHAR* const Words[RYFit::NumGames][4] = {
			{ TEXT("Delikler üst üste değil!") },
			{ TEXT("Çizgiden çıktın, geri dön."), TEXT("Çok hızlı, yavaşla.") },
			{ TEXT("Olmadı.") },
			{ TEXT("Olmadı.") },
			{ TEXT("Kenara çarptı! Tam üstünde indir."), TEXT("Çok sallanıyor, önce durdur.") },
			{ TEXT("Dişler yuvaya denk değil, çevir.") },
			{ TEXT("Püskürdü! Boru yanlış dönük.") },
			{ TEXT("Burada kaçak yok.") },
			{ TEXT("Olmadı.") },
			{ TEXT("Motor kaydı! Üçünü eşit kaldır.") },
			{ TEXT("Bacaklar eğilecek, hizala.") },
			{ TEXT("Rengi tutmuyor!"), TEXT("Kırmızıya girdi, geri tepti!") } };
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
		OutStatus = bFits ? TEXT("Tuttu, çak!") : TEXT("Delikleri üst üste getir");
		Good(bFits);
		Key(TEXT("LMB"), TEXT("Tut"), !bL);
		Key(TEXT("Mouse"), TEXT("Yukarı it"), bL && !bFits);
		Key(TEXT("RMB"), TEXT("Çak"), bFits);
		break;
	}
	case 2:
	{
		const RYFit::FSeam& G = static_cast<const RYFit::FSeam&>(Game);
		const int32 Gap = G.Gap();
		bool bLeftOut = false;
		for (int32 I = Gap + 3; I < RYFit::FSeam::Cells; ++I)
		{
			bLeftOut |= G.Fill[I] >= 1;
		}
		OutStatus = bLeftOut ? TEXT("Boşluk kaldı, kapat") : TEXT("Dikişi boydan boya çek");
		Out.StatusTone = bLeftOut ? ERYTactileHudTone::Warn : Out.StatusTone;
		Key(TEXT("LMB"), TEXT("Kaynak yap"), !G.bArc);
		Key(TEXT("Mouse"), TEXT("Çizgiyi izle"), G.bArc);
		break;
	}
	case 3:
	{
		const RYFit::FSill& G = static_cast<const RYFit::FSill&>(Game);
		if (G.Done[0] < 1)
		{
			const bool bFits = bL && FMath::Abs(G.End) <= RYFit::FSill::Fit * 1.3;
			OutStatus = bFits ? TEXT("Kabarcık ortada, bekle") : TEXT("Kabarcığı ortaya getir");
			Good(bFits);
			Key(TEXT("LMB"), TEXT("Kirişi tut"), !bL);
			Key(TEXT("Mouse"), TEXT("Kaldır, indir"), bL);
			break;
		}
		OutStatus = TEXT("İki cıvatayı sık");
		Key(TEXT("LMB"), TEXT("Kolu tut"), G.Held < 0);
		Key(TEXT("Mouse"), TEXT("Saat yönünde çevir"), G.Held >= 0);
		break;
	}
	case 4:
	{
		const bool bShut = Game.Done[0] >= 1;
		OutStatus = bShut ? TEXT("Dört perçini bas") : TEXT("Sacı sağa çek, kapat");
		Key(TEXT("LMB"), bShut ? TEXT("Perçinle") : TEXT("Tut"), bShut || !bL);
		Key(TEXT("Mouse"), bShut ? TEXT("Sıradaki delik") : TEXT("Sağa çek"), !bShut && bL);
		break;
	}
	case 5:
		if (Game.Done[0] >= 1)
		{
			OutStatus = TEXT("Oturdu, kelepçeyi kapat!");
			Good(true);
			Key(TEXT("RMB"), TEXT("Kilitle"), true);
			break;
		}
		OutStatus = TEXT("Koniyi tam üstüne indir");
		Key(TEXT("Mouse"), TEXT("Salınımı karşıla"), !bL);
		Key(TEXT("LMB"), TEXT("İndir"), bL);
		Key(TEXT("RMB"), TEXT("Kaldır"));
		break;
	case 6:
	{
		const RYFit::FPorthole& G = static_cast<const RYFit::FPorthole&>(Game);
		const bool bFits = G.Held >= 0 && FMath::Abs(G.Angle[G.Held]) <= RYFit::FPorthole::Fit;
		OutStatus = bFits ? TEXT("Dişler yuvada, it!") : TEXT("Dişleri yuvaya çevir");
		Good(bFits);
		Key(TEXT("LMB"), TEXT("Camı tut"), G.Held < 0);
		Key(TEXT("Mouse"), TEXT("Çevir"), G.Held >= 0 && !bFits);
		Key(TEXT("RMB"), TEXT("İçeri it"), bFits);
		break;
	}
	case 7:
		OutStatus = TEXT("Vanadan motora yol yap");
		Key(TEXT("LMB"), TEXT("Çevir"));
		Key(TEXT("RMB"), TEXT("Ters çevir"));
		Key(TEXT("LMB"), TEXT("Soldaki vana: aç"));
		break;
	case 8:
	{
		const RYFit::FLeak& G = static_cast<const RYFit::FLeak&>(Game);
		bool bOpen = false;
		for (int32 I = 0; I < G.Num; ++I)
		{
			bOpen |= G.Done[I] < 1 && G.Done[I] >= RYFit::FLeak::Found;
		}
		OutStatus = bOpen ? TEXT("Kaçak bulundu, bantla!") : TEXT("Köpükle, kaçağı bul");
		Key(TEXT("LMB"), TEXT("Köpük sür"), !bOpen);
		Key(TEXT("RMB"), TEXT("Tut, yukarı aşağı sar"), bOpen);
		break;
	}
	case 9:
	{
		const RYFit::FRoll& G = static_cast<const RYFit::FRoll&>(Game);
		if (G.Done[0] < 1)
		{
			OutStatus = TEXT("Tankı sallayıp yatağa aşır");
			Key(TEXT("LMB"), TEXT("İt"), !bL);
			Key(TEXT("Mouse"), TEXT("Sallandığı yöne it"), bL);
		}
		else if (G.Done[1] < 1)
		{
			OutStatus = TEXT("Yerinde, kayışı kapat!");
			Good(true);
			Key(TEXT("LMB"), TEXT("Kilitle"), true);
		}
		else
		{
			OutStatus = TEXT("Yakıt hortumunu tak");
			Key(TEXT("LMB"), TEXT("Hortumu tut"), !G.bHose);
			Key(TEXT("Mouse"), TEXT("Tanka götür"), G.bHose);
		}
		break;
	}
	case 10:
	{
		const RYFit::FJacks& G = static_cast<const RYFit::FJacks&>(Game);
		const bool bLeans = G.Lean > RYFit::FJacks::Creaks;
		OutStatus = bLeans ? TEXT("Yatıyor, öbürüne geç!") : TEXT("Üçünü eşit kaldır");
		Out.StatusTone = bLeans ? ERYTactileHudTone::Warn : Out.StatusTone;
		Key(TEXT("LMB"), TEXT("Kolu tut"), G.Held < 0);
		Key(TEXT("Mouse"), TEXT("Saat yönünde çevir"), G.Held >= 0);
		break;
	}
	case 11:
	{
		const RYFit::FTune& G = static_cast<const RYFit::FTune&>(Game);
		if (G.Done[0] < 1)
		{
			const bool bOver = FVector2D(G.ChipX, G.ChipY - RYFit::FTune::SocketY).Size() <= RYFit::FTune::ChipFit;
			OutStatus = bOver ? TEXT("Tam üstünde, bastır!") : TEXT("Çipi yuvaya hizala");
			Good(bOver);
			Key(TEXT("Mouse"), TEXT("Hizala"), !bOver);
			Key(TEXT("LMB"), TEXT("Bastır"), bOver);
		}
		else if (!G.IsSoldered())
		{
			OutStatus = TEXT("Dört köşeyi lehimle");
			Key(TEXT("Mouse"), TEXT("Bacağa götür"), !bL && G.PadAt() < 0);
			Key(TEXT("LMB"), TEXT("Basılı tut: lehimle"), bL || G.PadAt() >= 0);
		}
		else
		{
			const bool bFits = G.Matches(1.0);
			OutStatus = bFits ? TEXT("Tuttu, bekle") : TEXT("Yeşil dalgayı turuncuya oturt");
			Good(bFits);
			Key(TEXT("LMB"), TEXT("Düğmeyi tut"), G.Held < 0);
			Key(TEXT("Mouse"), TEXT("Çevir"), G.Held >= 0 && !bFits);
		}
		break;
	}
	case 12:
	{
		const RYFit::FIgnite& G = static_cast<const RYFit::FIgnite&>(Game);
		if (!G.IsPlugged())
		{
			OutStatus = TEXT("Kabloyu kendi rengine tak");
			Key(TEXT("LMB"), TEXT("Fişi tut"), G.Held < 0);
			Key(TEXT("Mouse"), TEXT("Kutba götür"), G.Held >= 0);
		}
		else if (!G.bOn)
		{
			OutStatus = TEXT("Şalteri kaldır");
			Key(TEXT("LMB"), TEXT("Şalter"), true);
		}
		else
		{
			const bool bGreen = G.Gauge >= RYFit::FIgnite::GreenFrom && G.Gauge <= RYFit::FIgnite::GreenTo;
			const bool bHigh = G.Gauge > RYFit::FIgnite::GreenTo;
			OutStatus = bHigh ? TEXT("Fazla basınç, bırak!") : bGreen ? TEXT("Yeşilde, böyle tut") : TEXT("İbreyi yeşile getir");
			Good(bGreen);
			Out.StatusTone = bHigh ? ERYTactileHudTone::Warn : Out.StatusTone;
			Key(TEXT("LMB"), TEXT("Basınç ver"), !bHigh);
		}
		break;
	}
	default:
		break;
	}
}
