"""Independent scalar operator checks against the native ONNX implementation."""
import unittest
import numpy as np
import onnx
from onnx import helper, TensorProto, numpy_helper
import onnxruntime as ort
from onnx.reference import ReferenceEvaluator
from partition import QuantizeLinear, DequantizeLinear

class LegacyTest(unittest.TestCase):
    def run_pair(self,op,x,scale,zero,output_type):
        inputs=[helper.make_tensor_value_info("x",helper.np_dtype_to_tensor_dtype(x.dtype),list(x.shape))]
        outputs=[helper.make_tensor_value_info("y",output_type,list(x.shape))]
        initializers=[numpy_helper.from_array(np.asarray(scale,dtype=np.float32),name="scale"),numpy_helper.from_array(np.asarray(zero),name="zero")]
        node=helper.make_node(op,["x","scale","zero"],["y"])
        model=helper.make_model(helper.make_graph([node],"legacy",inputs,outputs,initializer=initializers),opset_imports=[helper.make_opsetid("",11)],ir_version=8)
        onnx.checker.check_model(model)
        actual=ReferenceEvaluator(model,new_ops=[QuantizeLinear,DequantizeLinear],optimized=False).run(None,{"x":x})[0]
        options=ort.SessionOptions()
        options.intra_op_num_threads=1
        options.inter_op_num_threads=1
        expected=ort.InferenceSession(model.SerializeToString(),sess_options=options,providers=["CPUExecutionProvider"]).run(None,{"x":x})[0]
        np.testing.assert_array_equal(actual,expected)
        return actual

    def test_dequantize_unsigned_signed(self):
        for dtype,zero in [(np.uint8,128),(np.int8,-3)]:
            x=np.array([0,1,127],dtype=dtype)
            actual=self.run_pair("DequantizeLinear",x,.25,np.array(zero,dtype=dtype),TensorProto.FLOAT)
            np.testing.assert_array_equal(actual,(x.astype(np.float32)-zero)*.25)

    def test_quantize_saturation_and_ties(self):
        x=np.array([-1000.,-1.25,-.75,-.25,.25,.75,1.25,1000.],dtype=np.float32)
        for dtype,t in [(np.uint8,TensorProto.UINT8),(np.int8,TensorProto.INT8)]:
            self.run_pair("QuantizeLinear",x,.5,np.array(0,dtype=dtype),t)

if __name__=="__main__":unittest.main()
